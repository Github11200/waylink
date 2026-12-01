import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from instagraph import auth
from instagraph.ig_client import AuthError, IGClient


class SessionsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'session.json'
        self.client = MagicMock(user_id='me', username='me')
        self.client.verify = AsyncMock()
        self.client.close = AsyncMock()
        self.factory = MagicMock(return_value=self.client)
        self.sessions = auth.SessionManager(network='LinkedIn', client_factory=self.factory, path=self.path,
                                            username='', password='', required=('li_at', 'JSESSIONID'), strict=True)
        self.session = {'cookies': {'li_at': 'secret', 'JSESSIONID': '"ajax:test"'}, 'user_agent': 'test'}

    async def asyncTearDown(self):
        await self.sessions.close()
        self.tmp.cleanup()

    async def test_logged_out_until_browser_session_verified(self):
        self.assertFalse(self.sessions.info()['logged_in'])
        with patch.object(auth, 'browser_login', new=AsyncMock(return_value=self.session)) as login:
            await self.sessions.login()
        login.assert_awaited_once()
        self.assertTrue(self.sessions.info()['logged_in'])
        self.assertEqual(self.sessions.user_pk, 'me')
        self.assertEqual(json.loads(self.path.read_text()), self.session)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    async def test_saved_session_reused_without_browser(self):
        auth.save_session(self.session, self.path)
        with patch.object(auth, 'browser_login', new=AsyncMock()) as login:
            await self.sessions.init()
            self.assertIs(await self.sessions.ensure(), self.client)
        login.assert_not_awaited()

    async def test_expired_saved_session_removed(self):
        auth.save_session(self.session, self.path)
        self.client.verify.side_effect = AuthError('expired')
        await self.sessions.init()
        self.assertFalse(self.path.exists())
        self.assertFalse(self.sessions.info()['logged_in'])
        self.client.close.assert_awaited_once()

    async def test_network_failure_never_activates_linkedin(self):
        self.client.verify.side_effect = RuntimeError('offline')
        with patch.object(auth, 'browser_login', new=AsyncMock(return_value=self.session)):
            await self.sessions.login()
        self.assertFalse(self.sessions.info()['logged_in'])
        self.assertEqual(self.sessions.error, 'offline')
        self.assertFalse(self.path.exists())
        self.client.close.assert_awaited_once()

    async def test_duplicate_login_and_shutdown_cancel(self):
        blocked = asyncio.Event()
        async def wait(*args, **kwargs):
            await blocked.wait()
        with patch.object(auth, 'browser_login', side_effect=wait) as login:
            self.sessions.start_login()
            self.sessions.start_login()
            await asyncio.sleep(0)
            self.assertEqual(login.call_count, 1)
            await self.sessions.close()
        self.assertFalse(self.sessions.logging_in)
        self.assertTrue(self.sessions._login_task.done())

    async def test_logout_clears_identity_and_session(self):
        with patch.object(auth, 'browser_login', new=AsyncMock(return_value=self.session)):
            await self.sessions.login()
        await self.sessions.logout()
        await asyncio.sleep(0)
        self.assertFalse(self.sessions.info()['logged_in'])
        self.assertIsNone(self.sessions.user_pk)
        self.assertFalse(self.path.exists())

    def test_corrupt_or_old_storage_state_ignored(self):
        for content in ('bad', '[]', '{"cookies": []}', '{"cookies":{"li_at":"x"}}'):
            self.path.write_text(content)
            self.assertIsNone(auth.load_saved(self.path, ('li_at', 'JSESSIONID')))


class BrowserLoginTests(unittest.IsolatedAsyncioTestCase):
    async def test_instagram_waits_for_remember_account_and_security_screens(self):
        for pending in ('/accounts/onetap/', '/accounts/login/', '/challenge/', '/checkpoint/'):
            with self.subTest(pending=pending):
                page = MagicMock()
                page.goto = AsyncMock()
                page.is_closed.return_value = False
                page.url = 'https://www.instagram.com' + pending
                page.evaluate = AsyncMock(return_value='agent')
                context = MagicMock()
                context.new_page = AsyncMock(return_value=page)
                context.cookies = AsyncMock(return_value=[
                    {'name': 'sessionid', 'value': 'test'},
                    {'name': 'ds_user_id', 'value': '1'},
                ])
                browser = MagicMock()
                browser.new_context = AsyncMock(return_value=context)
                browser.close = AsyncMock()
                browser.is_connected.return_value = True
                playwright = MagicMock()
                playwright.chromium.launch = AsyncMock(return_value=browser)
                manager = MagicMock()
                manager.__aenter__ = AsyncMock(return_value=playwright)
                manager.__aexit__ = AsyncMock(return_value=False)
                waits = []

                async def advance(seconds):
                    waits.append(seconds)
                    page.url = 'https://www.instagram.com/'

                with patch('playwright.async_api.async_playwright', return_value=manager), patch.object(auth, '_dismiss_cookie_banner', new=AsyncMock()), patch.object(auth.asyncio, 'sleep', side_effect=advance):
                    await auth.browser_login('', '', lambda _: None)
                self.assertIn(1, waits, 'Cookies must not close a pending login screen')
                browser.close.assert_awaited_once()

    async def test_both_networks_use_same_browser_flow(self):
        for network, cookies, field in (
            ('LinkedIn', {'li_at':'x', 'JSESSIONID':'"ajax:y"'}, 'session_key'),
            ('Instagram', {'sessionid':'x', 'ds_user_id':'1'}, 'username'),
        ):
            with self.subTest(network=network):
                page = MagicMock()
                page.goto = AsyncMock()
                page.evaluate = AsyncMock(return_value='agent')
                page.is_closed.return_value = False
                page.url = "https://www.linkedin.com/feed/"
                locator = MagicMock()
                locator.wait_for = AsyncMock()
                locator.fill = AsyncMock()
                locator.press = AsyncMock()
                page.locator.return_value.first = locator
                context = MagicMock()
                context.new_page = AsyncMock(return_value=page)
                context.cookies = AsyncMock(return_value=[{'name':k,'value':v} for k,v in cookies.items()])
                browser = MagicMock()
                browser.new_context = AsyncMock(return_value=context)
                browser.close = AsyncMock()
                browser.is_connected.return_value = True
                playwright = MagicMock()
                playwright.chromium.launch = AsyncMock(return_value=browser)
                manager = MagicMock()
                manager.__aenter__ = AsyncMock(return_value=playwright)
                manager.__aexit__ = AsyncMock(return_value=False)
                with patch('playwright.async_api.async_playwright', return_value=manager), patch.object(auth, '_dismiss_cookie_banner', new=AsyncMock()), patch.object(auth.asyncio, 'sleep', new=AsyncMock()):
                    result = await auth.browser_login('user', 'password', lambda _: None, network=network)
                self.assertEqual(result['cookies'], cookies)
                self.assertIn(field, page.locator.call_args_list[0].args[0])
                self.assertFalse(playwright.chromium.launch.call_args.kwargs['headless'])
                browser.close.assert_awaited_once()

    async def test_launch_failure_is_actionable(self):
        manager = MagicMock()
        playwright = MagicMock()
        playwright.chromium.launch = AsyncMock(side_effect=RuntimeError('no display'))
        manager.__aenter__ = AsyncMock(return_value=playwright)
        manager.__aexit__ = AsyncMock(return_value=False)
        with patch('playwright.async_api.async_playwright', return_value=manager):
            with self.assertRaisesRegex(RuntimeError, 'BROWSER_PATH'):
                await auth.browser_login('', '', lambda _: None, network='LinkedIn')

    async def test_window_closed_timeout_and_cancellation_close_browser(self):
        for scenario in ('closed', 'timeout', 'cancelled'):
            with self.subTest(scenario=scenario):
                tab = MagicMock(url='https://www.linkedin.com/checkpoint/challenge')
                tab.goto = AsyncMock()
                tab.is_closed.return_value = scenario == 'closed'
                context = MagicMock()
                context.new_page = AsyncMock(return_value=tab)
                context.cookies = AsyncMock(return_value=[])
                browser = MagicMock()
                browser.new_context = AsyncMock(return_value=context)
                browser.is_connected.return_value = True
                browser.close = AsyncMock()
                playwright = MagicMock()
                playwright.chromium.launch = AsyncMock(return_value=browser)
                manager = MagicMock()
                manager.__aenter__ = AsyncMock(return_value=playwright)
                manager.__aexit__ = AsyncMock(return_value=False)
                # A local fake clock avoids changing the event loop's clock.
                fake_time = MagicMock()
                fake_time.monotonic.side_effect = [0, 301] if scenario == 'timeout' else [0, 1]
                expected = asyncio.CancelledError if scenario == 'cancelled' else RuntimeError
                with patch('playwright.async_api.async_playwright', return_value=manager), patch.object(auth, '_dismiss_cookie_banner', new=AsyncMock()), patch.object(auth, 'time', fake_time), patch.object(auth.asyncio, 'sleep', new=AsyncMock(side_effect=asyncio.CancelledError)):
                    with self.assertRaises(expected):
                        await auth.browser_login('', '', lambda _: None, network='LinkedIn')
                browser.close.assert_awaited_once()


class InstagramCompatibilityTests(unittest.IsolatedAsyncioTestCase):
    async def test_html_api_failure_preserves_saved_session_without_activating(self):
        import httpx

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'instagram.json'
            session = {'cookies': {'sessionid': '123:test'}, 'user_agent': 'test'}
            auth.save_session(session, path)
            client = IGClient(session['cookies'])
            await client.http.aclose()
            client.http = httpx.AsyncClient(transport=httpx.MockTransport(
                lambda request: httpx.Response(200, text='<html>generic page</html>')
            ), base_url='https://www.instagram.com')
            manager = auth.SessionManager(client_factory=lambda *args: client, path=path)
            with patch.object(auth.config, 'IG_SESSIONID', ''):
                await manager.init()
            self.assertFalse(manager.info()['logged_in'])
            self.assertEqual(json.loads(path.read_text()), session)
            self.assertIn('saved session has been kept', manager.error)
            self.assertTrue(client.http.is_closed)

    async def test_default_manager_uses_instagram_environment_session(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'instagram.json'
            client = MagicMock(user_id='123', username=None)
            client.verify = AsyncMock()
            client.close = AsyncMock()
            manager = auth.SessionManager(client_factory=MagicMock(return_value=client), path=path)
            try:
                with patch.object(auth.config, 'IG_SESSIONID', '123:session'), patch.object(auth, 'browser_login', new=AsyncMock()) as login:
                    await manager.init()
                    self.assertIs(await manager.ensure(), client)
                    self.assertEqual(manager.network, 'Instagram')
                    self.assertEqual(json.loads(path.read_text())['cookies']['ds_user_id'], '123')
                    login.assert_not_awaited()
            finally:
                await manager.close()
