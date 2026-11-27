import unittest
from unittest.mock import AsyncMock, patch

import httpx

from instagraph.ig_client import AuthError, IGError, NotAllowed
from instagraph.linkedin_client import LinkedInClient


def profile(name):
    return {'entityUrn': f'urn:li:fsd_profile:{name}', 'publicIdentifier': name,
            'firstName': name.title(), 'lastName': 'Person'}


def page(names, total, start=0):
    return {'data': {'*elements': [f'connection:{n}' for n in names],
                     'paging': {'total': total, 'start': start, 'count': 40}},
            'included': [p for n in names for p in (
                {'entityUrn': f'connection:{n}', '*connectedMemberResolutionResult': f'urn:li:fsd_profile:{n}'},
                profile(n))]}


def search_page(names, total, start=0):
    records = [{'$type': 'com.linkedin.voyager.dash.search.EntityResultViewModel',
                'entityUrn': f'urn:li:fsd_entityResultViewModel:(urn:li:fsd_profile:{name},SEARCH_SRP,DEFAULT)',
                'navigationUrl': f'https://www.linkedin.com/in/{name}/',
                'title': {'text': name.title()}} for name in names]
    return {'data': {'data': {'searchDashClustersByAll': {
        'metadata': {'totalResultCount': total, 'blockedQuery': False},
        'paging': {'start': start, 'count': len(names), 'total': total},
        'elements': [{'items': [{'item': {'entityResult': None, '*promoCard': 'promo'}}]},
                     {'items': [{'item': {'*entityResult': r['entityUrn']}} for r in records]}],
    }}}, 'included': records + [profile('unrelated-recommendation')]}


class ClientTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = LinkedInClient({'li_at': 'test', 'JSESSIONID': '"ajax:test"'}, 'test-agent')
        self.client.configure(1, 0)
        self.requests = []

    async def asyncTearDown(self):
        await self.client.close()

    def transport(self, handler):
        async def respond(request):
            self.requests.append(request)
            return handler(request)
        self.client.http._transport = httpx.MockTransport(respond)
        self.client.http._mounts = {}

    async def test_verify_identity_and_linkedin_headers(self):
        self.transport(lambda _: httpx.Response(200, json={'data': {'*miniProfile': 'urn:li:fsd_profile:me'}, 'included': [profile('me')]}))
        await self.client.verify()
        self.assertEqual(self.client.user_id, 'me')
        self.assertEqual(self.client.username, 'me')
        request = self.requests[0]
        self.assertEqual(request.url.host, 'www.linkedin.com')
        self.assertEqual(request.headers['csrf-token'], 'ajax:test')
        self.assertEqual(request.headers['user-agent'], 'test-agent')
        self.assertNotIn('x-ig-app-id', request.headers)
        self.assertIn('li_at=test', request.headers['cookie'])

    async def test_paginates_short_pages_when_total_says_more(self):
        self.client.user_id = 'me'
        self.transport(lambda r: httpx.Response(200, json=page(['a', 'b'], 3) if r.url.params['start']=='0' else page(['c'], 3, 2)))
        batches = [b async for b in self.client.iter_connections('me', 'connections', 100)]
        self.assertEqual([[u['pk'] for u in b] for b in batches], [['a', 'b'], ['c']])
        self.assertEqual(self.requests[1].url.params['start'], '2')
        self.assertIn('/relationships/dash/connections', self.requests[0].url.path)

    async def test_duplicate_page_is_error_not_success(self):
        self.client.user_id = 'me'
        self.transport(lambda _: httpx.Response(200, json=page(['a'], 5)))
        with self.assertRaisesRegex(IGError, 'repeated'):
            _ = [b async for b in self.client.iter_connections('me', 'connections', 100)]

    async def test_malformed_and_truncated_pages(self):
        self.client.user_id = 'me'
        for data in ({'data': {}}, page([], 10), {'data': {'elements': [{}]}}):
            with self.subTest(data=data):
                self.transport(lambda _: httpx.Response(200, json=data))
                with self.assertRaises(IGError):
                    _ = [b async for b in self.client.iter_connections('me', 'connections', 100)]

    async def test_empty_list_and_limit(self):
        self.client.user_id = 'me'
        self.transport(lambda _: httpx.Response(200, json=page([], 0)))
        self.assertEqual([b async for b in self.client.iter_connections('me', 'connections', 10)], [])
        self.transport(lambda _: httpx.Response(200, json=page(['a','b'], 10)))
        self.assertEqual(len([u for b in [b async for b in self.client.iter_connections('me', 'connections', 1)] for u in b]), 1)

    async def test_auth_and_redirects_never_forward_cookies(self):
        for response in (httpx.Response(401), httpx.Response(403), httpx.Response(999),
                         httpx.Response(302, headers={'location':'/checkpoint/challenge'}),
                         httpx.Response(200, text='<html>login</html>')):
            self.transport(lambda _: response)
            with self.assertRaises(AuthError):
                await self.client.verify()
        self.transport(lambda _: httpx.Response(302, headers={'location':'https://example.com'}))
        before = len(self.requests)
        with self.assertRaises(IGError):
            await self.client.verify()
        self.assertEqual(len(self.requests), before + 1)

    async def test_rate_limit_retries_using_shared_pacing(self):
        responses = iter([httpx.Response(429), httpx.Response(200, json={'ok': True})])
        self.transport(lambda _: next(responses))
        with patch.object(self.client, '_wait_turn', new=AsyncMock()), patch.object(self.client, '_hit_rate_limit') as limited:
            self.assertEqual(await self.client._get('/voyager/api/me'), {'ok': True})
        limited.assert_called_once()

    async def test_missing_identity_rejected(self):
        self.transport(lambda _: httpx.Response(200, json={'data': {}}))
        with self.assertRaises(IGError):
            await self.client.verify()

    def test_missing_cookies(self):
        with self.assertRaises(AuthError):
            LinkedInClient({'li_at': 'test'})

    async def test_all_600_connections_survive_unresolved_member_on_second_page(self):
        self.client.user_id = 'me'
        def response(request):
            start = int(request.url.params['start'])
            names = [f'person-{i}' for i in range(start, min(start + 40, 600))]
            payload = page(names, 600, start)
            payload['data']['paging'].pop('total')  # Actual LinkedIn response omits total.
            if start == 40:
                missing = payload['included'][2]
                missing.pop('*connectedMemberResolutionResult')
                missing['connectedMember'] = 'urn:li:fsd_profile:ACoHiddenMember'
                payload['included'].pop(3)
            return httpx.Response(200, json=payload)
        self.transport(response)
        users = [u for batch in [b async for b in self.client.iter_connections('me','connections',1000)] for u in batch]
        self.assertEqual(len(users), 600)
        hidden = next(u for u in users if u['pk'] == 'ACoHiddenMember')
        self.assertTrue(hidden['is_private'])
        self.assertEqual(self.requests[-1].url.params['start'], '600')

    async def test_profile_lookup_uses_current_dash_endpoint(self):
        def response(request):
            if request.url.path != '/voyager/api/identity/dash/profiles':
                return httpx.Response(410)
            self.assertEqual(request.url.params['memberIdentity'], 'new-person')
            return httpx.Response(200, json={'data': {'*elements':['urn:li:fsd_profile:new-person']}, 'included':[profile('new-person')]})
        self.transport(response)
        user = await self.client.profile('new-person')
        self.assertEqual(user['username'], 'new-person')


    async def test_member_connections_paginate_and_exclude_recommendations(self):
        self.client.user_id = 'me'
        self.client.member_ids['alice'] = 'ACoAlice'
        def response(request):
            # GraphQL rejects form-encoding the entire variables expression.
            self.assertIn(b'variables=(', request.url.raw_path)
            self.assertIn('connectionOf,value:List(ACoAlice)', str(request.url))
            start = 0 if 'start:0' in str(request.url) else 2
            return httpx.Response(200, json=search_page(['bob','carol'] if start == 0 else ['dave'], 3, start))
        self.transport(response)
        batches = [b async for b in self.client.iter_connections('alice','connections',100)]
        self.assertEqual([[u['pk'] for u in b] for b in batches], [['bob','carol'],['dave']])
        self.assertEqual(len(self.requests), 2)
        self.assertNotIn('alice', self.client.limited_members)

    async def test_search_limit_is_partial_not_complete(self):
        self.client.member_ids['alice'] = 'ACoAlice'
        self.transport(lambda _: httpx.Response(200, json=search_page(['bob'], 20)))
        batches = [b async for b in self.client.iter_connections('alice','connections',1)]
        self.assertEqual(len(batches), 1)
        self.assertIn('alice', self.client.limited_members)

    async def test_blocked_and_malformed_search_are_not_empty_networks(self):
        self.client.member_ids['alice'] = 'ACoAlice'
        blocked = search_page([], 0)
        blocked['data']['data']['searchDashClustersByAll']['metadata']['blockedQuery'] = True
        for payload in (blocked, {'data': {}}, search_page([], 50)):
            with self.subTest(payload=payload):
                self.transport(lambda _: httpx.Response(200, json=payload))
                with self.assertRaises(IGError):
                    _ = [b async for b in self.client.iter_connections('alice','connections',100)]

    async def test_repeated_search_page_stops(self):
        self.client.member_ids['alice'] = 'ACoAlice'
        self.transport(lambda _: httpx.Response(200, json=search_page(['bob'], 10)))
        with self.assertRaisesRegex(IGError, 'repeated'):
            _ = [b async for b in self.client.iter_connections('alice','connections',100)]
