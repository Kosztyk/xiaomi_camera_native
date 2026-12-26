"""Offline config entry lifecycle tests with slow cloud reads and simulated rotation."""

import ast
import asyncio
from copy import deepcopy
from dataclasses import dataclass
import logging
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from test_ip029a import load_stream_options

COMP = Path(__file__).resolve().parents[1] / "custom_components/xiaomi_camera_native"


def setup_functions(env):
    exec((COMP / "const.py").read_text(), env)
    tree = ast.parse((COMP / "__init__.py").read_text())
    tree.body = [
        node for node in tree.body
        if getattr(node, "module", "") == "__future__"
        or getattr(node, "name", "") in {"RuntimeData", "async_setup_entry", "_options_updated"}
    ]
    exec(compile(tree, "setup", "exec"), env)
    return env


class AlertStartupTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.blocked = asyncio.Event()
        self.pending = []
        self.order = []
        self.token = {"service_token": "old"}
        cloud = SimpleNamespace(
            authenticate=AsyncMock(), credentials=SimpleNamespace(persistent=self.token.copy)
        )
        self.entry = SimpleNamespace(
            data={"region": "cn", "service_token": "old", "devices": [
                {"did": did, "model": "test"} for did in ("a", "b", "c")
            ]},
            options={}, entry_id="test", add_update_listener=Mock(),
            async_on_unload=Mock(), async_create_background_task=self.spawn,
        )
        self.hass = SimpleNamespace(
            config_entries=SimpleNamespace(
                async_update_entry=Mock(side_effect=lambda entry, data: setattr(entry, "data", data)),
                async_forward_entry_setups=AsyncMock(side_effect=self.forward),
                async_reload=AsyncMock(),
            ), bus=Mock(),
        )
        self.env = setup_functions(dict(
            dataclass=dataclass, deepcopy=deepcopy, _LOGGER=logging.getLogger(__name__),
            async_create_clientsession=Mock(), DummyCookieJar=Mock(), XiaomiCloud=lambda *_: cloud,
            CameraAddressResolver=Mock(), CameraDevice=SimpleNamespace, get_ffmpeg_manager=Mock(),
            StreamOptions=load_stream_options(),
            CameraSession=lambda cloud, dev, opts, *a, **kw: SimpleNamespace(
                device=dev, options=opts, channel=kw.get("channel", 0)
            ),
            LoopbackServer=lambda _: SimpleNamespace(start=AsyncMock(), close=AsyncMock()),
            async_register_frontend=AsyncMock(), DetectionCoordinator=self.coordinator,
            PLATFORMS=["camera", "button", "sensor", "binary_sensor"],
            _cleanup_removed_camera_devices=Mock(), _cleanup_unsupported_ipc020_tilt_entities=Mock(),
            EVENT_HOMEASSISTANT_STOP="stop",
        ))

    async def asyncTearDown(self):
        self.blocked.set()
        await asyncio.gather(*self.pending)

    def coordinator(self, hass, entry, cloud, device, interval, save):
        async def refresh():
            if device.did == "a":
                await self.blocked.wait()
            self.order.append(device.did)
        return SimpleNamespace(async_refresh=refresh, interval=interval, save=save)

    async def forward(self, entry, platforms):
        self.order.append("platforms")

    def spawn(self, hass, coro, name):
        self.order.append("spawn")
        self.pending.append(asyncio.create_task(coro))

    async def start(self):
        self.assertTrue(await asyncio.wait_for(self.env["async_setup_entry"](self.hass, self.entry), 1))
        await asyncio.sleep(0)
        return self.entry.runtime_data.detection

    async def test_startup_respects_per_camera_quality_and_saved_overrides(self):
        self.entry.data["devices"] = [
            {"did": "a", "model": "xiaomi.camera.c01a01"},
            {"did": "b", "model": "mxiang.camera.c301"},
            {"did": "c", "model": "chuangmi.camera.079ae2"},
            {"did": "d", "model": "xiaomi.camera.c01a01"},
            {"did": "e", "model": "xiaomi.camera.c01a01"},
        ]
        self.entry.options["profiles"] = {
            "a": {"transport": "tcp"},
            "d": {"quality": "hd"},
            "e": {"quality": "2"},
        }
        before = deepcopy(self.entry.options)
        await self.start()
        sessions = self.entry.runtime_data.sessions
        self.assertEqual(
            {did: session.options.quality for did, session in sessions.items()},
            {"a": "auto", "b": "auto", "c": "hd", "d": "hd", "e": "2"},
        )
        self.assertEqual(sessions["a"].options.transport, "tcp")
        self.assertEqual(self.entry.options, before)

    async def test_dual_lens_camera_creates_two_sessions_and_one_alert_coordinator(self):
        self.entry.data["devices"] = [
            {"did": "a", "model": "chuangmi.camera.075ae1"},
        ]
        self.entry.options["profiles"] = {
            "a": {"transport": "tcp", "quality": "auto", "alerts_enabled": True},
        }
        coordinators = await self.start()
        sessions = self.entry.runtime_data.sessions
        self.assertEqual(sorted(sessions), ["a", "a_ch2"])
        self.assertEqual(sessions["a"].channel, 0)
        self.assertEqual(sessions["a_ch2"].channel, 1)
        self.assertEqual(sessions["a_ch2"].options.transport, "tcp")
        self.assertEqual(sessions["a_ch2"].options.quality, "auto")
        self.assertEqual(len(coordinators), 1)

    async def test_lens_key_does_not_overwrite_another_camera(self):
        self.entry.data["devices"] = [
            {"did": "a", "model": "chuangmi.camera.075ae1"},
            {"did": "a_ch2", "model": "mxiang.camera.mod13"},
        ]
        await self.start()
        sessions = self.entry.runtime_data.sessions
        self.assertEqual(len(sessions), 3)
        self.assertEqual(sessions["a_ch2"].device.did, "a_ch2")
        self.assertEqual(sessions["a_ch2_"].channel, 1)
        self.assertEqual(sessions["a_ch2_"].device.did, "a")

    async def test_upgrade_does_not_poll_by_default(self):
        self.assertEqual(await self.start(), [])
        self.assertEqual(self.order, ["platforms"])

    async def test_slow_camera_does_not_block_setup_or_second_camera(self):
        self.entry.options["profiles"] = {
            "a": {"alerts_enabled": True, "alert_interval": 120},
            "b": {"alerts_enabled": True},
            "c": {"alerts_enabled": False},
        }
        coordinators = await self.start()
        self.assertEqual([c.interval for c in coordinators], [120, 30])
        self.assertEqual(self.order, ["platforms", "spawn", "spawn", "b"])
        self.assertFalse(self.pending[0].done())

    async def test_idle_rotation_saved_once_and_late_poll_cannot_overwrite_reauth(self):
        self.entry.options["profiles"] = {"b": {"alerts_enabled": True}}
        coordinator, = await self.start()
        self.token.update(service_token="rotated")
        coordinator.save()
        coordinator.save()
        self.assertEqual(self.entry.data["service_token"], "rotated")
        self.hass.config_entries.async_update_entry.assert_called_once()
        await self.env["_options_updated"](self.hass, self.entry)
        self.hass.config_entries.async_reload.assert_not_awaited()
        self.entry.data = dict(self.entry.data, service_token="new login")
        coordinator.save()
        self.assertEqual(self.entry.data["service_token"], "new login")
