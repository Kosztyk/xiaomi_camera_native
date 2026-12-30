"""Model boundaries, live video requirements and no-retry behavior."""

import asyncio
import importlib
from pathlib import Path
import struct
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

MODEL = "chuangmi.camera.ipc019"


class Ipc019SessionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        package = ModuleType("_ipc019_policy")
        package.__path__ = [
            str(Path(__file__).resolve().parents[1] / "custom_components/xiaomi_camera_native/protocol")
        ]
        self.enterContext(patch.dict(sys.modules, {
            package.__name__: package,
            package.__name__ + ".cloud": SimpleNamespace(
                Provisioning=SimpleNamespace, LegacyProvisioning=type("Legacy", (), {}),
                CameraDevice=SimpleNamespace, XiaomiCloud=Mock,
            ),
            package.__name__ + ".crypto": SimpleNamespace(
                shared_key=Mock(return_value=b"k" * 32),
                encode_media=lambda key, data: data, decode_media=lambda key, data: data,
            ),
        }))
        self.api = importlib.import_module(package.__name__ + ".session")
        self.cs2 = importlib.import_module(package.__name__ + ".cs2")
        self.cloud = SimpleNamespace(provision=AsyncMock(), legacy_provision_ipc020=AsyncMock())
        self.api.PAN_TILT_SETTLE_TIME = 0

    def session(self, model=MODEL, channel=0, **profile):
        device = SimpleNamespace(model=model, did="test", host="192.0.2.12")
        options = self.api.StreamOptions.from_profile(profile, model=model)
        return self.api.CameraSession(self.cloud, device, options, channel=channel)

    async def test_new_and_beta_profiles_get_stable_controls_without_an_opt_in(self):
        profiles = [
            {},
            {"experimental_legacy_tutk": True, "experimental_pan_tilt": True},
            {"experimental_ipc019_ptz": "true"},
            {"experimental_ipc019_ptz": 1},
        ]
        profiles.extend(
            {"experimental_miss_tutk": lan, "experimental_ipc019_ptz": ptz}
            for lan in (False, True) for ptz in (False, True)
        )
        for profile in profiles:
            with self.subTest(profile=profile):
                s = self.session(**profile)
                self.assertTrue(s.supports_pan_tilt)
                self.assertEqual(s.supported_pan_tilt_directions, ("left", "right", "up", "down"))
                self.assertFalse(s.pan_tilt_experimental)
                self.assertFalse(s._uses_legacy_tutk)
                self.assertFalse(s.pan_tilt_ready)
                with self.assertRaisesRegex(self.api.ProtocolError, "Open the live view"):
                    await s.pan_tilt("left")
        self.cloud.provision.assert_not_awaited()

    async def test_beta_settings_cannot_enable_other_models_or_secondary_lenses(self):
        for model, channel in ((MODEL + "x", 0), (MODEL, 1), ("chuangmi.camera.ipc020", 0)):
            s = self.session(model, channel, experimental_miss_tutk=True, experimental_ipc019_ptz=True)
            self.assertFalse(s.supports_pan_tilt)
            self.assertFalse(s._uses_legacy_tutk)

    async def test_session_ignores_beta_flags_and_resets_tutk_status_on_cs2(self):
        for enabled in (False, True):
            s = self.session(experimental_miss_tutk=enabled)
            s.protocol = "tutk+udp"
            s.miss_tutk_sdk = "TUTK/25"
            await s._provision_camera()
            options = self.cloud.provision.await_args.kwargs
            self.assertEqual(set(options), {"on_vendor"})
            options["on_vendor"]("cs2")
            self.assertEqual(s.miss_vendor, "cs2")
            self.assertEqual(s.miss_tutk_stage, "not_selected")
            self.assertEqual(s.miss_tutk_sdk, "unknown")
            self.assertIsNone(s.protocol)
        self.cloud.legacy_provision_ipc020.assert_not_awaited()

    async def test_cs2_auto_with_ptz_requires_live_decoded_video(self):
        s = self.session()
        self.assertFalse(s.pan_tilt_experimental)
        self.assertEqual(s.supported_pan_tilt_directions, ("left", "right", "up", "down"))
        with self.assertRaisesRegex(self.api.ProtocolError, "Open the live view"):
            await s.pan_tilt("down")
        self.cloud.provision.assert_not_awaited()
        creds = SimpleNamespace(vendor="cs2", public=b"k" * 32, private=b"a" * 32,
                                 device_public=b"b" * 32, signature="test")
        self.cloud.provision.return_value = creds
        connection = self.cs2.CS2Connection()
        connection.protocol = "cs2+tcp"
        connection.write_command = AsyncMock()
        async def receive(channel, timeout=15):
            if channel == 2:
                return struct.pack("<IIIIQ8x", 10, 4, 1, 1, 10) + b"x" * 10
            if timeout is None:
                await asyncio.Event().wait()
            return b'\x01\x01\x00\x00{"result":"success"}'
        connection.read_channel = receive
        with patch.object(self.cs2.CS2Connection, "connect", AsyncMock(return_value=connection)) as dial:
            s._client = await s._connect_client(start_video=True)
            self.addAsyncCleanup(s.close)
            dial.assert_awaited_once_with(s.host, "auto", port=32108)
            self.assertEqual(s.protocol, "cs2+tcp")
            self.assertFalse(s.pan_tilt_ready)
            s.status = "streaming"
            self.assertFalse(s.pan_tilt_ready)
            await s._client.read_video()
            self.assertTrue(s.pan_tilt_ready)
            connection.write_command.reset_mock()
            await s.pan_tilt("down")
            connection.write_command.assert_awaited_once_with(
                0x1001, struct.pack(">I", 0x112) + b'{"operation":4}', retry=False
            )
            async with s._connection_lock:
                pending = asyncio.create_task(s.pan_tilt("up"))
                await asyncio.sleep(0)
                self.assertTrue(s._ptz_busy)
                connection._error = self.api.TransportError("disconnected")
            with self.assertRaisesRegex(self.api.TransportError, "Open the live view"):
                await pending
            self.assertFalse(s.pan_tilt_ready)
            self.assertEqual(connection.write_command.await_count, 1)
            self.assertEqual(dial.await_count, 1)

    async def test_cs2_udp_does_not_repeat_an_unacknowledged_step(self):
        connection = self.cs2.CS2Connection()
        connection._send = AsyncMock()
        with self.assertRaisesRegex(self.api.TransportError, "acknowledge"):
            await connection.write_command(0x1001, b"example", retry=False)
        self.assertEqual(connection._send.await_count, 1)
        self.assertIsNone(connection._ack)
