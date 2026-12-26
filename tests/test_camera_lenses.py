"""Exercise dual-lens routing through the camera platform and loopback HTTP server."""

import asyncio
from contextlib import asynccontextmanager
from runpy import run_path
import secrets
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

import test_alert_startup
from test_ip029a import COMP, _policy
from test_ipc020_horizontal_only import isolated_code


try:
    from aiohttp import ClientSession, web
except ImportError:
    web = None


@unittest.skipIf(web is None, "Install aiohttp to run the camera lens checks")
class CameraLensTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # Use the same HA config entry fixture as the alert tests, with real
        # session keys and HTTP routing in place of its session/server doubles.
        fixture = test_alert_startup.AlertStartupTests()
        await fixture.asyncSetUp()
        self.addAsyncCleanup(fixture.asyncTearDown)
        fixture.entry.data["devices"] = [
            dict(did="a", name="Dual", model="chuangmi.camera.075ae1", host="192.0.2.1"),
            dict(did="b", name="Outdoor", model="mxiang.camera.mod13", host="192.0.2.2"),
        ]
        fixture.env["CameraSession"] = isolated_code(
            "protocol/session.py", "CameraSession",
            ("__init__", "supported_pan_tilt_directions", "supports_pan_tilt",
             "pan_tilt_ready", "pan_tilt_experimental"),
            {**_policy(), "asyncio": asyncio, "H264StartupCache": Mock, "ENCODER_QUEUE_SIZE": 1},
        )
        fixture.env["LoopbackServer"] = isolated_code(
            "protocol/session.py", "LoopbackServer",
            ("__init__", "start", "source", "_stream", "close"),
            {"asyncio": asyncio, "secrets": secrets, "web": web},
        )
        await fixture.start()
        runtime = fixture.entry.runtime_data
        self.addAsyncCleanup(runtime.server.close)
        for session in runtime.sessions.values():
            session.close = AsyncMock()
            session.subscribe = self.video_source(session.device.did, session.channel)

        self.capture = AsyncMock(side_effect=self.read_stream)
        camera = isolated_code(
            "camera.py", "NativeXiaomiCamera",
            ("__init__", "stream_source", "async_camera_image", "_set_snapshot_error",
             "extra_state_attributes"),
            {**fixture.env, **run_path(str(COMP / "protocol/snapshot.py")),
             "DeviceInfo": SimpleNamespace, "async_get_snapshot": self.capture},
        )
        setup = isolated_code("camera.py", None, ("async_setup_entry",), {"NativeXiaomiCamera": camera})
        self.cameras = []
        await setup(fixture.hass, fixture.entry, self.cameras.extend)
        self.cameras.sort(key=lambda camera: camera._attr_unique_id)

    @staticmethod
    def video_source(did, channel):
        @asynccontextmanager
        async def subscribe():
            queue = asyncio.Queue()
            queue.put_nowait(f"{did}/{channel}".encode())
            queue.put_nowait(None)
            yield queue
        return subscribe

    @staticmethod
    async def read_stream(ffmpeg, source, **kwargs):
        async with ClientSession() as client, client.get(source) as response:
            response.raise_for_status()
            return await response.read()

    async def test_dual_lens_identity_and_single_lens_compatibility(self):
        first, second, outdoor = self.cameras
        self.assertEqual([c._attr_unique_id for c in self.cameras], ["a", "a_ch2", "b"])
        self.assertEqual(first._attr_device_info.identifiers, {("xiaomi_camera_native", "a")})
        self.assertEqual(first._attr_device_info.identifiers, second._attr_device_info.identifiers)
        self.assertEqual(
            [first._attr_translation_key, second._attr_translation_key], ["lens_1", "lens_2"]
        )
        self.assertIn("AW300", outdoor._attr_model)
        self.assertEqual(outdoor._attr_device_info.identifiers, {("xiaomi_camera_native", "b")})
        self.assertIsNone(outdoor._attr_name)
        attrs = [c.extra_state_attributes for c in self.cameras]
        self.assertEqual([a.get("channel") for a in attrs], [1, 2, None])
        self.assertFalse(any(a["pan_tilt_supported"] for a in attrs))

    async def test_simultaneous_snapshots_use_distinct_streams_and_caches(self):
        for _ in range(2):
            images = await asyncio.gather(*(camera.async_camera_image() for camera in self.cameras))
            self.assertEqual(images, [b"a/0", b"a/1", b"b/0"])
        self.assertEqual(self.capture.await_count, 3)
