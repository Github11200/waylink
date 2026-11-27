"""LinkedIn adapter for the same paced JSON transport used by Instagram.

Connection schema reference:
https://github.com/vicnaum/linkedin-toolkit/blob/main/references/endpoints.md
"""
import re
from urllib.parse import quote, unquote, urlparse

import httpx

from .ig_client import AuthError, DEFAULT_UA, IGClient, IGError, NotAllowed, RateLimited, _Retry


class LinkedInClient(IGClient):
    def __init__(self, cookies, user_agent=None):
        if not all(cookies.get(k) for k in ('li_at', 'JSESSIONID')):
            raise AuthError('LinkedIn session is incomplete — sign in again')
        super().__init__(cookies, user_agent)
        self.http.base_url = httpx.URL('https://www.linkedin.com')
        self.http.headers.clear()
        self.http.headers.update({
            'User-Agent': user_agent or DEFAULT_UA,
            'Accept': 'application/vnd.linkedin.normalized+json+2.1',
            'Accept-Language': 'en-US,en;q=0.9',
            'csrf-token': cookies['JSESSIONID'].strip('"'),
            'x-restli-protocol-version': '2.0.0',
            'Referer': 'https://www.linkedin.com/mynetwork/invite-connect/connections/',
        })
        self.http.cookies.clear()
        for key, value in cookies.items():
            self.http.cookies.set(key, value, domain='.linkedin.com', path='/')
        self.username = None
        self.account = None
        self.member_ids = {}
        self.limited_members = set()

    def _hit_rate_limit(self, why):
        super()._hit_rate_limit(why)
        self.message = self.message.replace('Instagram', 'LinkedIn')

    @staticmethod
    def _check(response):
        if response.status_code in (401, 403, 999) or (response.is_redirect and any(
            part in response.headers.get('location', '') for part in ('login', 'checkpoint', 'authwall')
        )):
            raise AuthError('LinkedIn session expired or needs an account check — sign in again')
        if response.status_code == 429:
            raise RateLimited('HTTP 429')
        if response.status_code >= 500:
            raise _Retry()
        if response.is_redirect:
            raise IGError('LinkedIn redirected its API request; connections could not be loaded')
        if response.status_code >= 400:
            raise NotAllowed(f'LinkedIn could not load this list (HTTP {response.status_code})')
        try:
            data = response.json()
        except ValueError as exc:
            raise AuthError('LinkedIn returned a web page — sign in again') from exc
        if not isinstance(data, dict):
            raise IGError('Unexpected LinkedIn response')
        return data

    @staticmethod
    def resolve(payload, value):
        if isinstance(value, dict):
            return value
        return next((item for item in payload.get('included', [])
                     if item.get('entityUrn') == value), {}) if value else {}

    def user(self, profile, member_urn=None):
        name = profile.get('publicIdentifier')
        urn = profile.get('entityUrn') or member_urn or ''
        member = urn.rsplit(':', 1)[-1] if re.fullmatch(r'urn:li:(?:fsd_profile|fs_miniProfile):[A-Za-z0-9_-]+', urn) else None
        if not name and not member:
            raise IGError('LinkedIn returned a connection without a member identifier')
        key = name.lower() if name else member
        if member:
            self.member_ids[key] = member
        return {'pk': key, 'username': key,
                'full_name': ' '.join(filter(None, (profile.get('firstName'), profile.get('lastName')))) or 'LinkedIn member (profile unavailable)',
                'is_private': int(not name), 'is_verified': 0, 'pic': None}

    async def verify(self):
        payload = await self._get('/voyager/api/me')
        data = payload.get('data', payload)
        profile = self.resolve(payload, data.get('*miniProfile') or data.get('miniProfile'))
        if not profile.get('publicIdentifier'):
            raise IGError('LinkedIn did not return the signed-in account identity')
        self.account = self.user(profile)
        self.user_id = self.account['pk']
        self.username = self.account['username']

    async def profile(self, username):
        if self.account and username.lower() == self.username:
            return self.account
        payload = await self._get('/voyager/api/identity/dash/profiles', {
            'q': 'memberIdentity', 'memberIdentity': username,
            'decorationId': 'com.linkedin.voyager.dash.deco.identity.profile.FullProfile-76',
        })
        data = payload.get('data', payload)
        refs = data.get('*elements', data.get('elements'))
        if not isinstance(refs, list):
            raise IGError('LinkedIn changed its profile response')
        if not refs:
            raise NotAllowed('This LinkedIn profile is unavailable to your account')
        return self.user(self.resolve(payload, refs[0]))

    async def iter_connections(self, pk, kind, limit, page_size=40):
        self.limited_members.discard(pk)
        if pk != self.user_id:
            async for batch in self._member_connections(pk, min(limit, 1000), page_size):
                yield batch
            return
        seen = set()
        start = 0
        while len(seen) < limit:
            payload = await self._get('/voyager/api/relationships/dash/connections', {
                'q': 'search', 'start': start, 'count': min(page_size, limit - len(seen)),
                'sortType': 'RECENTLY_ADDED',
                'decorationId': 'com.linkedin.voyager.dash.deco.web.mynetwork.ConnectionListWithProfile-16',
            })
            data = payload.get('data', payload)
            elements = data.get('*elements', data.get('elements'))
            if not isinstance(elements, list):
                raise IGError('LinkedIn changed its connections response; loading stopped')
            users = []
            for ref in elements:
                element = self.resolve(payload, ref)
                profile = self.resolve(payload, element.get('*connectedMemberResolutionResult')
                                       or element.get('connectedMemberResolutionResult'))
                users.append(self.user(profile, element.get('connectedMember')))
            fresh = [u for u in users if u['pk'] not in seen]
            fresh = list({u['pk']: u for u in fresh}.values())
            total = data.get('paging', {}).get('total')
            if elements and not fresh:
                raise IGError('LinkedIn repeated a connections page; loading stopped')
            if not elements:
                if isinstance(total, int) and start < total:
                    raise IGError('LinkedIn stopped before all connections were returned')
                return
            remaining = limit - len(seen)
            seen.update(u['pk'] for u in fresh)
            yield fresh[:remaining]
            start += len(elements)
            if isinstance(total, int) and start >= total:
                return
            if total is None and len(elements) < page_size:
                return


    # Verified against the current LinkedIn web client. Rest.li punctuation must
    # remain literal in the URL; only individual values are percent-encoded.
    SEARCH_QUERY = 'voyagerSearchDashClusters.e438ab99259203e9c1cd3f358e217282'

    @staticmethod
    def search_collection(payload):
        data = payload.get('data', payload)
        data = data.get('data', data)
        data = data.get('searchDashClustersByAll', data)
        if not isinstance(data.get('elements'), list):
            raise IGError('LinkedIn changed its connection-search response')
        metadata = data.get('metadata') or {}
        if metadata.get('blockedQuery'):
            raise NotAllowed('LinkedIn is not allowing this connection search right now')
        return data

    def search_users(self, payload, data):
        # Only follow actual result references. `included` also contains people
        # from ads, insights and recommendations, who are not connection edges.
        records = []
        def visit(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    if key in ('*entityResult', 'entityResult'):
                        if child is None:
                            continue
                        record = self.resolve(payload, child)
                        if not record:
                            raise IGError('LinkedIn returned an unresolved search result')
                        records.append(record)
                    elif isinstance(child, (dict, list)):
                        visit(child)
            elif isinstance(value, list):
                for child in value:
                    visit(child)
        visit(data['elements'])
        users = []
        for record in records:
            member = re.search(r'urn:li:fsd_profile:([A-Za-z0-9_-]+)', record.get('entityUrn', ''))
            if not member:
                raise IGError('LinkedIn returned a search result without a member identifier')
            parsed = urlparse(record.get('navigationUrl') or '')
            match = re.fullmatch(r'/in/([^/]+)/?', parsed.path) if parsed.hostname in ('www.linkedin.com', 'linkedin.com') else None
            slug = unquote(match[1]) if match else None
            # Obfuscated IDs are case sensitive, unlike vanity slugs.
            if slug == member[1]:
                slug = None
            title = record.get('title') or ''
            title = title.get('text', '') if isinstance(title, dict) else title
            person = self.user({'publicIdentifier': slug, 'entityUrn': 'urn:li:fsd_profile:' + member[1],
                                'firstName': title, 'lastName': ''})
            users.append(person)
        return users

    async def _member_connections(self, pk, limit, page_size):
        if pk not in self.member_ids:
            await self.profile(pk)
        member = self.member_ids.get(pk)
        if not member:
            raise NotAllowed('LinkedIn did not expose this member’s connection list')
        start = 0
        seen = set()
        while len(seen) < limit:
            count = min(page_size, limit - len(seen))
            query = ('(flagshipSearchIntent:SEARCH_SRP,queryParameters:List('
                     '(key:resultType,value:List(PEOPLE)),'
                     f'(key:connectionOf,value:List({quote(member, safe="")}))),includeFiltersInResponse:false)')
            path = (f'/voyager/api/graphql?variables=(start:{start},origin:FACETED_SEARCH,'
                    f'query:{query},count:{count})&queryId={self.SEARCH_QUERY}')
            payload = await self._get(path)
            data = self.search_collection(payload)
            users = self.search_users(payload, data)
            total = (data.get('metadata') or {}).get('totalResultCount', (data.get('paging') or {}).get('total'))
            fresh = list({u['pk']: u for u in users if u['pk'] not in seen}.values())
            if users and not fresh:
                raise IGError('LinkedIn repeated a connection-search page; loading stopped')
            if not users:
                if isinstance(total, int) and start < total:
                    raise NotAllowed('LinkedIn did not expose the remaining connections; loaded connections are saved')
                return
            remaining = limit - len(seen)
            seen.update(u['pk'] for u in fresh)
            yield fresh[:remaining]
            start += len(users)
            if isinstance(total, int) and start >= total:
                return
            if total is None and len(users) < count:
                return
        self.limited_members.add(pk)
