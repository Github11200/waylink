"""LinkedIn routes backed by Instagram's session, crawler, and graph machinery."""
import asyncio
import re
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import config
from .auth import SessionManager
from .crawler import Crawler, CrawlOptions
from .db import GraphDB
from .ig_client import AuthError, IGError, NotAllowed
from .linkedin_client import LinkedInClient


def profile_name(value):
    value = value.strip()
    if '://' in value or 'linkedin.com/' in value:
        parsed = urlparse(value if '://' in value else 'https://' + value)
        match = re.fullmatch(r'/in/([^/]+)/?', parsed.path)
        if parsed.hostname not in ('linkedin.com', 'www.linkedin.com') or not match:
            raise HTTPException(400, 'Use a linkedin.com/in/ profile URL')
        value = match[1]
    value = value.lstrip('@')
    value = value if value.startswith('ACo') else value.lower()
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', value):
        raise HTTPException(400, 'Enter a LinkedIn profile URL or identifier')
    return value


class ConnectionCrawler(Crawler):
    async def _crawl_one(self, client, row):
        count = 0
        try:
            async for batch in client.iter_connections(row['pk'], 'connections', self.opts.max_per_list):
                self.db.upsert_users(batch, row['depth'] + 1)
                self.db.add_edges([(a, b) for u in batch if u['pk'] != row['pk']
                                   for a, b in ((row['pk'], u['pk']), (u['pk'], row['pk']))])
                count += len(batch)
        except Exception as exc:
            self.error = str(exc)
            raise
        limited = row['pk'] in client.limited_members
        self.db.mark_lists(row['pk'], not limited, not limited)
        if limited:
            client.message = 'Loaded the first 1,000 visible connections; LinkedIn search may limit further results'
        return 'partial' if limited else 'done', count, count


# A fresh database excludes the old manually imported reporting graph.
store = GraphDB(config.DATA_DIR / 'linkedin-graph.db')
sessions = SessionManager(network='LinkedIn', client_factory=LinkedInClient,
                          path=config.DATA_DIR / 'linkedin-session-v2.json',
                          username=config._env('LINKEDIN_USERNAME'), password=config._env('LINKEDIN_PASSWORD'),
                          required=('li_at', 'JSESSIONID'), strict=True)
crawler = ConnectionCrawler(store, sessions)
crawler.opts = CrawlOptions(depth=1, max_accounts=1, max_per_list=200000, concurrency=1)
router = APIRouter(prefix='/api/linkedin')


def user_json(row):
    return dict(pk=row['pk'], username=row['username'], full_name=row['full_name'], note=row['note'],
                private=row['is_private'], verified=0, status=row['status'],
                crawled=int(row['status'] in ('done', 'partial')), deg=row['deg'])


async def resolve(value):
    name = profile_name(value)
    row = store.find_username(name)
    if row:
        return row
    try:
        client = await sessions.ensure()
        person = await client.profile(name)
    except AuthError as exc:
        raise HTTPException(401, str(exc)) from exc
    except NotAllowed as exc:
        raise HTTPException(404, str(exc)) from exc
    except IGError as exc:
        raise HTTPException(502, str(exc)) from exc
    store.upsert_users([person], 0 if person['pk'] == sessions.user_pk else 99)
    return store.get_user(person['pk'])


@router.get('/status')
async def status():
    return {'session': sessions.info(), 'crawl': await asyncio.to_thread(crawler.status)}


@router.post('/login')
async def login():
    if crawler.running:
        raise HTTPException(409, 'Stop loading connections before signing in again')
    sessions.start_login()
    return {'ok': True}


@router.post('/logout')
async def logout():
    if crawler.running:
        raise HTTPException(409, 'Stop loading connections first')
    await sessions.logout()
    return {'ok': True}


@router.get('/me')
async def me():
    return {'username': sessions.username, 'pk': sessions.user_pk}


@router.get('/graph')
def graph(root='', min_degree: int = 3, max_nodes: int = 2000, focus='', extra=''):
    return store.graph(root or store.get_meta('seed'), max(0, min_degree),
                       max(10, min(max_nodes, 50000)), focus, extra.split(',')[:200])


class ExploreRequest(BaseModel):
    username: str


@router.post('/explore')
async def explore(req: ExploreRequest):
    name = profile_name(req.username)
    if name == sessions.username and store.get_meta('seed') not in (None, sessions.user_pk):
        if crawler.running:
            raise HTTPException(409, 'Stop loading connections before switching accounts')
        store.clear()
    row = await resolve(name)
    queued = False
    if row['pk'] == sessions.user_pk:
        store.set_meta('seed', row['pk'])
        store.set_meta('seed_username', row['username'])
    if not row['is_private'] and row['status'] not in ('done', 'partial', 'crawling'):
        queued = await crawler.expand(row['pk'])
    return {'user': user_json(store.get_user(row['pk'])), 'queued': queued}


@router.get('/user/{pk}')
def user(pk: str):
    row = store.get_user(pk)
    if not row:
        raise HTTPException(404, 'Unknown LinkedIn profile')
    return user_json(row)


@router.get('/connections/{pk}')
def connections(pk: str):
    return {'connections': store.connections(pk)}


class ExpandRequest(BaseModel):
    pk: str


@router.post('/expand')
async def expand(req: ExpandRequest):
    if not store.get_user(req.pk):
        raise HTTPException(404, 'Unknown LinkedIn profile')
    if store.get_user(req.pk)['is_private']:
        raise HTTPException(400, 'LinkedIn has not exposed readable details for this member')
    return {'ok': True, 'queued': await crawler.expand(req.pk)}


class RouteRequest(BaseModel):
    origin: str
    destination: str
    mutual_only: bool = False
    deepen: bool = False


@router.post('/route')
async def route(req: RouteRequest):
    source, target = await resolve(req.origin), await resolve(req.destination)
    if source['pk'] == target['pk']:
        raise HTTPException(400, 'From and To are the same person')
    async def search():
        return await asyncio.to_thread(store.routes, source['pk'], target['pk'], req.mutual_only)

    fetched = []
    try:
        routes = await search()
        if not routes:
            ends = [r['pk'] for r in (source, target)
                    if not r['is_private'] and r['status'] not in ('done', 'partial', 'crawling', 'skipped')]
            if ends:
                await crawler.crawl_many(ends, 'route search')
                fetched.extend(ends)
                routes = await search()
        if not routes and req.deepen:
            candidates = await asyncio.to_thread(store.frontier, [source['pk'], target['pk']], 4)
            await crawler.crawl_many(candidates, 'searching deeper')
            fetched.extend(candidates)
            routes = await search()
    except AuthError as exc:
        raise HTTPException(401, str(exc)) from exc
    except IGError as exc:
        raise HTTPException(502, str(exc)) from exc

    problems = [store.get_user(pk)['note'] for pk in fetched if store.get_user(pk)['note']]
    message = 'No route yet in the LinkedIn connections visible to your account.'
    if problems:
        message += ' ' + ' '.join(dict.fromkeys(problems))
    more = await asyncio.to_thread(store.frontier, [source['pk'], target['pk']], 1)
    return {'origin': user_json(store.get_user(source['pk'])), 'destination': user_json(store.get_user(target['pk'])),
            'found': bool(routes), 'routes': routes, 'fetched': len(fetched),
            'can_deepen': bool(more) and not routes, 'message': message}


@router.post('/crawl/stop')
async def stop():
    await crawler.stop()
    return {'ok': True}


@router.post('/settings')
def settings():
    # LinkedIn connections are symmetric; Instagram list toggles do not apply.
    return {'ok': True}


@router.post('/reset')
async def reset():
    await crawler.stop()
    store.clear()
    crawler.seed = None
    crawler.log.clear()
    return {'ok': True}


@router.get('/export')
def export():
    return JSONResponse(store.export(), headers={'Content-Disposition': 'attachment; filename="linkedin.json"'})
