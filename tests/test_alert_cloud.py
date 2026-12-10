"""Mi Home alert endpoint and shared login regression tests using offline responses."""

import asyncio
from contextlib import asynccontextmanager
import json
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from test_ipc020_recovery import load_cloud


@asynccontextmanager
async def response(status=200, body=None):
    yield SimpleNamespace(
        status=status, headers={},
        content=SimpleNamespace(read=AsyncMock(side_effect=[json.dumps(body).encode(), b""])),
    )


def alerts(*events):
    return response(body={"code": 0, "data": {"thirdPartPlayUnits": list(events)}})


class AlertCloudTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.module = load_cloud()
        self.http = SimpleNamespace(get=Mock(), post=Mock())
        self.cloud = self.module.XiaomiCloud(self.http, "de")
        self.device = SimpleNamespace(did="test", model="model")
        self.cloud.credentials = self.module.Credentials(
            user_id="account", pass_token="pass", service_token="original", security=b"key"
        )
        self.logins = 0

        async def login(client, user_id, pass_token):
            self.logins += 1
            client.credentials = self.module.Credentials(
                user_id=user_id, pass_token=pass_token, service_token="new", security=b"new"
            )

        self.module.XiaomiCloud.login_with_token = login

    async def poll(self):
        return await self.cloud.camera_events(self.device, 100, 200)

    async def test_get_uses_signed_query_region_and_batch(self):
        events = [{"createTime": 170}, {"createTime": 140}]
        self.http.get.return_value = alerts(*events)
        sign = Mock(return_value=({"signature": "fixture"}, b""))
        self.module.encrypt_cloud_request = sign
        self.assertEqual(await self.poll(), events)
        path = "/common/app/get/eventlist"
        self.assertEqual(self.http.get.call_args.args[0], "https://de.business.smartcamera.api.io.mi.com" + path)
        kwargs = self.http.get.call_args.kwargs
        self.assertFalse(kwargs["allow_redirects"])
        self.assertEqual(kwargs["params"], {"signature": "fixture"})
        self.assertNotIn("data", kwargs)
        self.assertEqual(sign.call_args.kwargs["method"], "GET")
        self.assertEqual(sign.call_args.args[1], path)
        params = json.loads(sign.call_args.args[2])
        self.assertEqual(params["limit"], 20)
        self.assertEqual(params["region"], "DE")
        self.assertEqual((params["beginTime"], params["endTime"]), (100, 200))
        self.assertEqual(
            self.module.XiaomiCloud(self.http, "cn").camera_url,
            "https://business.smartcamera.api.io.mi.com",
        )

    async def test_malformed_envelopes_do_not_look_like_empty_success(self):
        for body in (
            {"code": []}, {"code": False}, {"code": 0}, {"code": 0, "data": {}},
            {"code": 0, "data": {"thirdPartPlayUnits": "bad"}},
            {"code": 0, "data": {"thirdPartPlayUnits": [None]}},
        ):
            self.http.get.return_value = response(body=body)
            with self.subTest(body=body), self.assertRaises(self.module.CloudError):
                await self.poll()
        self.http.get.return_value = alerts()
        self.assertEqual(await self.poll(), [])

    async def test_six_denials_do_not_rotate_or_probe_credentials(self):
        self.http.get.side_effect = lambda *a, **kw: response(403)
        for _ in range(6):
            with self.assertRaisesRegex(self.module.CloudError, "403"):
                await self.poll()
        self.assertEqual(self.http.get.call_count, 6)
        self.http.post.assert_not_called()
        self.assertEqual(self.logins, 0)
        self.assertEqual(self.cloud.credentials.service_token, "original")

    async def test_alert_only_auth_failure_has_account_wide_cooldown(self):
        now = 100.0
        self.module.monotonic = lambda: now
        self.http.get.side_effect = lambda *a, **kw: response(body={"code": -10001})
        self.http.post.side_effect = lambda *a, **kw: response(body={"code": 0, "result": {}})
        for did in ("a", "b", "c"):
            self.device.did = did
            with self.assertRaises(self.module.CloudError):
                await self.poll()
        self.assertEqual(self.http.post.call_count, 1)
        now += self.module.ALERT_AUTH_COOLDOWN
        with self.assertRaises(self.module.CloudError):
            await self.poll()
        self.assertEqual(self.http.post.call_count, 2)
        self.assertEqual(self.logins, 0)

    async def test_concurrent_expiry_rotates_once_and_retries_signed_get(self):
        ready = asyncio.Event()
        requests = []

        @asynccontextmanager
        async def get(url, *, cookies, **kwargs):
            token = cookies["serviceToken"]
            requests.append(token)
            if token == "original":
                if len(requests) == 2:
                    ready.set()
                await ready.wait()
                result = response(401)
            else:
                result = alerts()
            async with result as reply:
                yield reply

        self.http.get = get
        self.http.post.return_value = response(401)
        async with asyncio.timeout(2):
            self.assertEqual(await asyncio.gather(self.poll(), self.poll()), [[], []])
        self.assertEqual(requests, ["original", "original", "new", "new"])
        self.assertEqual(self.logins, 1)
        self.http.post.assert_called_once()

    async def test_failed_probe_preserves_credentials_and_video_can_refresh(self):
        self.http.get.side_effect = lambda *a, **kw: response(401)
        self.http.post.side_effect = [
            response(503), response(401), response(body={"code": 0, "result": "ok"})
        ]
        for _ in range(2):
            with self.assertRaises(self.module.CloudError):
                await self.poll()
        self.assertEqual(self.http.post.call_count, 1)
        self.assertEqual(self.logins, 0)
        self.assertEqual(await self.cloud.request("/device/devicepass", {}), "ok")
        self.assertEqual(self.logins, 1)

    async def test_slow_alert_probe_does_not_block_video_request(self):
        started = asyncio.Event()
        done = asyncio.Event()

        @asynccontextmanager
        async def post(url, **kwargs):
            if url.endswith("/device_list_page"):
                started.set()
                await done.wait()
            async with response(body={"code": 0, "result": "ok"}) as reply:
                yield reply

        self.http.get.return_value = response(401)
        self.http.post = post
        task = asyncio.create_task(self.poll())
        try:
            async with asyncio.timeout(2):
                await started.wait()
                self.assertEqual(await self.cloud.request("/device/devicepass", {}), "ok")
        finally:
            done.set()
            with self.assertRaises(self.module.CloudError):
                await task
