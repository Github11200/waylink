import unittest
from unittest.mock import AsyncMock

import httpx

from instagraph.ig_client import AuthError, IGClient, IGError


class InstagramResponseTests(unittest.TestCase):
    def test_html_error_reports_safe_diagnostics_not_expired_session_guess(self):
        response = httpx.Response(
            200, headers={'content-type': 'text/html'},
            text='<html><input type="password">private-account-data</html>',
        )
        with self.assertRaises(AuthError) as error:
            IGClient._check(response)
        message = str(error.exception)
        self.assertIn('HTTP 200', message)
        self.assertIn('login form: yes', message)
        self.assertNotIn('private-account-data', message)
        self.assertNotIn('probably expired', message)

    def test_generic_html_does_not_claim_login_form(self):
        with self.assertRaises(IGError) as error:
            IGClient._check(httpx.Response(200, text='<html>generic page</html>'))
        self.assertNotIsInstance(error.exception, AuthError)
        self.assertIn('login form: no', str(error.exception))

    def test_json_responses_are_unchanged(self):
        self.assertEqual(IGClient._check(httpx.Response(200, json={'users': []})), {'users': []})

    def test_security_form_requires_account_check(self):
        with self.assertRaises(AuthError):
            IGClient._check(httpx.Response(200, text='<form action="/challenge/123/"></form>'))


class InstagramVerificationTests(unittest.IsolatedAsyncioTestCase):
    async def test_verifies_identity_without_requesting_following_list(self):
        client = IGClient({'sessionid': '123:test', 'ds_user_id': '123'})
        client._get = AsyncMock(return_value={'user': {'pk': 123, 'username': 'example'}})
        try:
            await client.verify()
            client._get.assert_awaited_once_with('/api/v1/accounts/current_user/', {'edit': 'true'})
            self.assertEqual(client.username, 'example')
        finally:
            await client.close()

    async def test_unconfirmed_identity_is_not_accepted_or_reported_as_expired(self):
        client = IGClient({'ds_user_id': '123'})
        try:
            for data in ({}, {'user': {'pk': 456}}, {'user': []}):
                client._get = AsyncMock(return_value=data)
                with self.assertRaises(IGError) as error:
                    await client.verify()
                self.assertNotIsInstance(error.exception, AuthError)
        finally:
            await client.close()
