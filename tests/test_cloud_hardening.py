"""Offline regression checks for authentication boundaries and malformed replies."""

from contextlib import asynccontextmanager
import traceback
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from test_ipc020_recovery import load_cloud


@asynccontextmanager
async def response(*chunks, status=200, location=None):
    yield SimpleNamespace(
        status=status,
        cookies={},
        headers={} if location is None else {"Location": location},
        content=SimpleNamespace(read=AsyncMock(side_effect=[*chunks, b""])),
    )


class CloudHardeningTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.module = load_cloud()
        self.http = Mock()
        self.cloud = self.module.XiaomiCloud(self.http)
        self.cloud.credentials = self.module.Credentials(
            user_id="one", pass_token="pass", security=b"key", service_token="token"
        )

    async def test_untrusted_challenge_urls_never_requested(self):
        for url in (
            "http://account.xiaomi.com/path",
            "https://account.xiaomi.com:8080/path",
            "https://user@account.xiaomi.com/path",
            "https://account.xiaomi.com.external.invalid/path",
            "https://other.mi.com/path",
            "https://[bad/path",
        ):
            for method in (self.cloud._captcha, self.cloud._start_verification):
                with self.subTest(url=url, method=method.__name__):
                    with self.assertRaises(self.module.AuthenticationError):
                        await method(url + "?ticket=SECRET")
        self.http.request.assert_not_called()

    async def test_relative_captcha_and_exact_size_limit(self):
        self.http.request.return_value = response(b"ab", b"cd")
        with patch.object(self.module, "MAX_LOGIN_BYTES", 4):
            with self.assertRaises(self.module.LoginChallenge):
                await self.cloud._captcha("/captcha")
        self.assertEqual(self.http.request.call_args.args[1], "https://account.xiaomi.com/captcha")
        self.assertFalse(self.http.request.call_args.kwargs["allow_redirects"])

    async def test_each_redirect_checked_and_relative_redirect_supported(self):
        url = "https://api.io.mi.com:443/start"
        self.http.get.side_effect = [
            response(status=302, location="/finish"),
            response(status=302, location="//external.invalid/?token=SECRET"),
        ]
        with self.assertRaises(self.module.AuthenticationError) as caught:
            await self.cloud._finish_auth(url)
        self.assertNotIn("SECRET", str(caught.exception))
        self.assertEqual(
            [call.args[0] for call in self.http.get.call_args_list],
            [url, "https://api.io.mi.com:443/finish"],
        )

    async def test_url_transport_error_is_sanitized(self):
        self.http.get.side_effect = ValueError("bad url?ticket=SECRET")
        with self.assertRaises(self.module.CloudError) as caught:
            await self.cloud._finish_auth("https://api.io.mi.com/start?ticket=SECRET")
        self.assertNotIn("SECRET", "".join(traceback.format_exception(caught.exception)))

    async def test_login_and_cloud_stop_at_decoded_body_limit(self):
        with patch.object(self.module, "MAX_LOGIN_BYTES", 4):
            self.http.request.return_value = response(b"1234", b"5")
            with self.assertRaisesRegex(self.module.CloudError, "size limit"):
                await self.cloud._captcha("/captcha")
        with patch.object(self.module, "MAX_CLOUD_BYTES", 4):
            self.http.post.return_value = response(b"1234", b"5")
            with self.assertRaisesRegex(self.module.CloudError, "size limit"):
                await self.cloud.request("/test", {})

    async def test_deep_json_converted_to_safe_cloud_error(self):
        # The nesting limit differs by Python version.
        self.http.post.return_value = response(b"[]")
        with patch.object(self.module.json, "loads", side_effect=RecursionError):
            with self.assertRaisesRegex(self.module.CloudError, "Invalid Xiaomi cloud response"):
                await self.cloud.request("/test", {})

    async def test_new_password_attempt_drops_previous_account_fields(self):
        self.cloud._password_login = AsyncMock()
        await self.cloud.login("two", "password")
        self.assertEqual(self.cloud.credentials, self.module.Credentials())

    async def test_token_login_rejects_mismatched_account(self):
        self.cloud._auth["password"] = "previous"
        self.cloud._login_request = AsyncMock(return_value=(
            {"userId": "two", "serviceToken": "token", "ssecurity": "YQ==",
             "location": "https://api.io.mi.com/login"}, {}
        ))
        self.http.get.return_value = response()
        with self.assertRaisesRegex(self.module.AuthenticationError, "different account"):
            await self.cloud.login_with_token("one", "pass")
        self.assertEqual(self.cloud.credentials, self.module.Credentials())
        self.assertFalse(self.cloud._auth)

    async def test_bad_device_list_does_not_appear_empty(self):
        self.cloud.request = AsyncMock(return_value={"list": "invalid"})
        with self.assertRaises(self.module.CloudError):
            await self.cloud.devices()

    async def test_incomplete_discovery_cannot_replace_the_camera_selection(self):
        for result in ({}, {"list": [], "has_more": True}):
            self.cloud.request = AsyncMock(return_value=result)
            with self.assertRaises(self.module.CloudError):
                await self.cloud.devices()
        self.cloud.request = AsyncMock(return_value={"list": []})
        self.assertEqual(await self.cloud.devices(), [])

    async def test_null_signature_rejected_before_camera_connection(self):
        self.cloud.request = AsyncMock(return_value={
            "vendor": {"vendor": 4}, "public_key": "aa" * 32, "sign": None
        })
        with self.assertRaises(self.module.ProtocolError):
            await self.cloud.provision(SimpleNamespace(did="test", model="test"))
