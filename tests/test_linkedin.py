import asyncio
import tempfile
import re
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import FastAPI

from instagraph import auth, config
from instagraph.db import GraphDB
from instagraph.ig_client import AuthError
from test_linkedin_client import page, profile, search_page

# Import the router without opening any real user's graph.
_import_data = tempfile.TemporaryDirectory()
with patch.object(config, 'DATA_DIR', Path(_import_data.name)):
    from instagraph import linkedin
linkedin.store.conn.close()
_import_data.cleanup()


class FlowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = GraphDB(Path(self.tmp.name) / 'graph.db')
        self.api_requests = []
        self.networks = {}
        self.api_response = page(['alice', 'bob'], 2)
        def client_factory(cookies, user_agent=None):
            client = linkedin.LinkedInClient(cookies, user_agent)
            async def handler(request):
                self.api_requests.append(request)
                if request.url.path == '/voyager/api/me':
                    return httpx.Response(200, json={'miniProfile': profile('me')})
                if request.url.path == '/voyager/api/identity/dash/profiles':
                    name = request.url.params['memberIdentity']
                    return httpx.Response(200, json={'data': {'*elements': [f'urn:li:fsd_profile:{name}']}, 'included': [profile(name)]})
                if request.url.path == '/voyager/api/graphql':
                    member = re.search(r'connectionOf,value:List\(([^)]+)', str(request.url))[1]
                    start = int(re.search(r'start:(\d+)', str(request.url))[1])
                    count = int(re.search(r'count:(\d+)', str(request.url))[1])
                    names = self.networks.get(member, [])
                    return httpx.Response(200, json=search_page(names[start:start + count], len(names), start))
                if isinstance(self.api_response, Exception):
                    raise self.api_response
                if isinstance(self.api_response, httpx.Response):
                    return self.api_response
                return httpx.Response(200, json=self.api_response)
            client.http._transport = httpx.MockTransport(handler)
            client.http._mounts = {}
            return client
        self.sessions = auth.SessionManager(network='LinkedIn', client_factory=client_factory,
                                            path=Path(self.tmp.name) / 'session.json', username='', password='',
                                            required=('li_at','JSESSIONID'), strict=True)
        self.crawler = linkedin.ConnectionCrawler(self.store, self.sessions)
        self.crawler.opts = linkedin.CrawlOptions(depth=1, max_accounts=1, concurrency=1, delay_ms=0)
        self.patches = [patch.object(linkedin, name, value) for name, value in (
            ('store', self.store), ('sessions', self.sessions), ('crawler', self.crawler))]
        for p in self.patches:
            p.start()
        self.browser = patch.object(auth, 'browser_login', new=AsyncMock(return_value={
            'cookies': {'li_at':'test', 'JSESSIONID':'"ajax:test"'}, 'user_agent':'test'}))
        self.login_mock = self.browser.start()
        app = FastAPI()
        app.include_router(linkedin.router)
        self.http = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test')

    async def asyncTearDown(self):
        await self.crawler.stop()
        await self.sessions.close()
        await self.http.aclose()
        self.browser.stop()
        for p in reversed(self.patches):
            p.stop()
        self.store.conn.close()
        self.tmp.cleanup()

    async def sign_in_and_load(self):
        response = await self.http.post('/api/linkedin/login')
        self.assertEqual(response.status_code, 200)
        await self.sessions._login_task
        result = await self.http.post('/api/linkedin/explore', json={'username':'me'})
        self.assertEqual(result.status_code, 200)
        await self.crawler.task
        return result.json()

    async def test_login_to_graph_and_connections_and_logout(self):
        self.assertFalse((await self.http.get('/api/linkedin/status')).json()['session']['logged_in'])
        result = await self.sign_in_and_load()
        self.assertTrue(result['queued'])
        self.login_mock.assert_awaited_once()
        status = (await self.http.get('/api/linkedin/status')).json()
        self.assertTrue(status['session']['logged_in'])
        self.assertEqual(status['crawl']['done'], 1)
        graph = (await self.http.get('/api/linkedin/graph')).json()
        self.assertEqual({n['id'] for n in graph['nodes']}, {'me','alice','bob'})
        self.assertEqual(len(graph['links']), 2)
        self.assertTrue(all(e['m'] == 1 for e in graph['links']))
        connections = (await self.http.get('/api/linkedin/connections/me')).json()['connections']
        self.assertEqual({u['username'] for u in connections}, {'alice','bob'})
        self.assertEqual((await self.http.get('/api/linkedin/me')).json()['username'], 'me')
        exported = (await self.http.get('/api/linkedin/export')).json()
        self.assertEqual(len(exported['users']), 3)
        await self.http.post('/api/linkedin/logout')
        self.assertFalse(self.sessions.info()['logged_in'])
        self.assertEqual(self.store.counts()['users'], 3)

    async def test_routes_and_expansion_of_visible_networks(self):
        await self.sign_in_and_load()
        response = await self.http.post('/api/linkedin/route', json={'origin':'alice', 'destination':'bob'})
        self.assertEqual(response.json()['routes'][0]['hops'], 2)
        self.assertFalse(response.json()['can_deepen'])
        self.networks['alice'] = ['carol']
        response = await self.http.post('/api/linkedin/expand', json={'pk':'alice'})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['queued'])
        await self.crawler.task
        self.assertIn('carol', {u['pk'] for u in self.store.connections('alice')})
        self.assertEqual((await self.http.post('/api/linkedin/expand', json={'pk':'missing'})).status_code, 404)

    async def test_expired_session_invalidates_and_keeps_downloaded_data(self):
        await self.sign_in_and_load()
        self.store.mark('me', 'seen')
        self.api_response = httpx.Response(401)
        await self.http.post('/api/linkedin/expand', json={'pk':'me'})
        await self.crawler.task
        await asyncio.sleep(0)
        self.assertFalse(self.sessions.info()['logged_in'])
        self.assertFalse(self.sessions.path.exists())
        self.assertEqual(self.store.counts()['users'], 3)
        self.assertEqual(self.crawler.phase, 'error')

    async def test_partial_failure_preserves_first_page_and_retry_completes(self):
        await self.http.post('/api/linkedin/login')
        await self.sessions._login_task
        original = self.sessions.client._get
        call = 0
        async def fail_second(*args, **kwargs):
            nonlocal call
            call += 1
            if call == 1:
                return page(['alice'], 2)
            raise RuntimeError('connection failed')
        self.sessions.client._get = fail_second
        await self.http.post('/api/linkedin/explore', json={'username':'me'})
        await self.crawler.task
        self.assertEqual(self.store.get_user('me')['status'], 'error')
        self.assertEqual(len(self.store.connections('me')), 1)
        self.sessions.client._get = original
        await self.http.post('/api/linkedin/expand', json={'pk':'me'})
        await self.crawler.task
        self.assertEqual(self.store.get_user('me')['status'], 'done')
        self.assertEqual(len(self.store.connections('me')), 2)

    async def test_cancel_crawl_and_guard_logout(self):
        await self.http.post('/api/linkedin/login')
        await self.sessions._login_task
        started = asyncio.Event()
        async def wait(*args, **kwargs):
            started.set()
            await asyncio.Event().wait()
        self.sessions.client._get = wait
        await self.http.post('/api/linkedin/explore', json={'username':'me'})
        await started.wait()
        self.assertEqual((await self.http.post('/api/linkedin/logout')).status_code, 409)
        await self.http.post('/api/linkedin/crawl/stop')
        self.assertFalse(self.crawler.running)
        self.assertEqual(self.store.get_user('me')['status'], 'seen')

    async def test_reset_and_removed_endpoints(self):
        await self.sign_in_and_load()
        await self.http.post('/api/linkedin/reset')
        self.assertEqual(self.store.counts()['users'], 0)
        self.assertTrue(self.sessions.info()['logged_in'])
        for endpoint in ('import', 'session', 'fetch'):
            self.assertEqual((await self.http.post('/api/linkedin/' + endpoint, json={})).status_code, 404)

    def test_profile_validation(self):
        self.assertEqual(linkedin.profile_name('https://www.linkedin.com/in/Some-One/?x=1'), 'some-one')
        for name in ('https://evil.test/in/me', 'https://www.linkedin.com/company/test', '../bad'):
            with self.assertRaises(Exception):
                linkedin.profile_name(name)

    async def test_account_switch_replaces_old_graph(self):
        await self.sign_in_and_load()
        self.sessions.username = 'new-owner'
        self.sessions.user_pk = 'new-owner'
        self.sessions.client.username = 'new-owner'
        self.sessions.client.user_id = 'new-owner'
        self.sessions.client.account = self.sessions.client.user(profile('new-owner'))
        await self.http.post('/api/linkedin/explore', json={'username':'new-owner'})
        await self.crawler.task
        self.assertIsNone(self.store.get_user('me'))
        self.assertEqual(self.store.get_meta('seed'), 'new-owner')
        self.assertEqual(len(self.store.connections('new-owner')), 2)

    async def test_browser_ui_sign_in_load_connections_and_sign_out(self):
        from playwright.async_api import async_playwright
        if not config.BROWSER_PATH:
            self.skipTest('A Chromium browser is required for UI tests')
        static = Path(__file__).resolve().parents[1] / 'instagraph' / 'static'
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(executable_path=config.BROWSER_PATH, headless=True)
            try:
                tab = await browser.new_page()
                errors = []
                tab.on('pageerror', lambda error: errors.append(str(error)))
                async def respond(route):
                    request = route.request
                    url = httpx.URL(request.url)
                    if url.path.startswith('/api/linkedin/'):
                        response = await self.http.request(request.method, str(url.copy_with(scheme='http', host='test')),
                                                           content=request.post_data, headers={'content-type': 'application/json'})
                        await route.fulfill(status=response.status_code, body=response.content,
                                            content_type=response.headers.get('content-type', 'application/json'))
                    elif url.path.startswith('/static/'):
                        path = static / url.path.removeprefix('/static/')
                        await route.fulfill(path=str(path))
                    elif url.path == '/':
                        await route.fulfill(path=str(static / 'index.html'), content_type='text/html')
                    else:
                        await route.abort()
                await tab.route('**/*', respond)
                await tab.goto('http://instagraph.test/?network=linkedin')
                await tab.get_by_role('heading', name='Sign in to LinkedIn').wait_for()
                await tab.get_by_role('button', name='Sign In', exact=True).click()
                try:
                    await tab.wait_for_function("window.instagraph.state.from?.username === 'me'", timeout=10000)
                except Exception:
                    self.fail(str({'errors': errors, 'session': self.sessions.info(),
                                   'state': await tab.evaluate('({me: instagraph.state.me, from: instagraph.state.from})'), 'ui': await tab.locator('body').inner_text()}))
                await tab.wait_for_function("window.instagraph.state.conns.list?.length === 2")
                await tab.wait_for_function("window.instagraph.state.raw?.nodes?.length === 3 || window.instagraph.Graph.graphData().nodes.length === 3")
                self.assertTrue(await tab.locator('#conn-list').get_by_text('alice', exact=True).is_visible())
                self.networks['alice'] = ['carol']
                await tab.locator('#conn-list li[data-pk="alice"]').click()
                expand = tab.locator('#view-person [data-act="expand"]')
                self.assertTrue(await expand.is_enabled())
                await expand.click()
                await tab.wait_for_function("window.instagraph.Graph.graphData().nodes.some(n => n.id === 'carol')")
                await tab.locator('#view-person [data-act="back"]').click()
                self.networks['new-person'] = ['carol']
                await tab.locator('#to').fill('https://www.linkedin.com/in/new-person/')
                await tab.locator('#go').click()
                await tab.wait_for_function("window.instagraph.state.route?.result?.found === true")
                self.assertTrue(any(r.url.path == '/voyager/api/identity/dash/profiles' and r.url.params['memberIdentity'] == 'new-person' for r in self.api_requests))
                await tab.locator('#account-btn').click()
                await tab.get_by_role('button', name='Sign Out', exact=True).click()
                await tab.locator('[data-close]').click()
                await tab.get_by_role('heading', name='Sign in to LinkedIn').wait_for()
                self.assertEqual(errors, [])
                self.login_mock.assert_awaited_once()
            finally:
                await browser.close()


    async def test_unknown_profile_url_fetches_connections_and_finds_path(self):
        await self.sign_in_and_load()
        self.networks['new-person'] = ['alice']
        response = await self.http.post('/api/linkedin/route', json={
            'origin':'me', 'destination':'https://www.linkedin.com/in/new-person/'})
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertTrue(result['found'])
        self.assertEqual(result['fetched'], 1)
        self.assertEqual([step['pk'] for step in result['routes'][0]['steps']], ['me','alice','new-person'])
        self.assertTrue(any(r.url.path == '/voyager/api/graphql' for r in self.api_requests))

    async def test_search_deeper_expands_frontier_to_find_route(self):
        await self.sign_in_and_load()
        self.networks.update({'new-person':['carol'], 'alice':['carol']})
        response = await self.http.post('/api/linkedin/route', json={'origin':'me','destination':'new-person'})
        self.assertFalse(response.json()['found'])
        self.assertTrue(response.json()['can_deepen'])
        response = await self.http.post('/api/linkedin/route', json={'origin':'me','destination':'new-person','deepen':True})
        self.assertTrue(response.json()['found'])
        self.assertGreater(response.json()['fetched'], 0)

    async def test_hidden_member_is_saved_but_cannot_be_expanded(self):
        await self.sign_in_and_load()
        self.store.upsert_users([self.sessions.client.user({}, 'urn:li:fsd_profile:ACoHidden')], 1)
        response = await self.http.post('/api/linkedin/expand', json={'pk':'ACoHidden'})
        self.assertEqual(response.status_code, 400)
        self.assertIn('not exposed', response.json()['detail'])
        self.assertEqual(linkedin.profile_name('https://www.linkedin.com/in/ACoHidden'), 'ACoHidden')
