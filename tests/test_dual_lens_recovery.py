"""Simulate overlapping CW100 Dual handshakes without camera or cloud access."""

import asyncio
from dataclasses import replace
import logging
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

import test_alert_startup
from test_ipc020_horizontal_only import isolated_code

OLD = "192.0.2.1"
NEW = "192.0.2.2"


class DualLensRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        fixture = self.fixture = test_alert_startup.AlertStartupTests()
        await fixture.asyncSetUp()
        self.addAsyncCleanup(fixture.asyncTearDown)
        self.entry = fixture.entry
        self.entry.data["devices"] = [
            {"did": "a", "model": "chuangmi.camera.075ae1", "host": OLD}
        ]
        self.entry.options["profiles"] = {"a": {"host": OLD, "quality": "sd"}}
        self.save = fixture.hass.config_entries.async_update_entry
        self.save.side_effect = lambda entry, **updates: vars(entry).update(updates)
        self.connect = AsyncMock()
        fixture.env["CameraSession"] = isolated_code(
            "protocol/session.py", "CameraSession",
            ("__init__", "_address_candidates", "_connect_client", "_try_addresses", "sync_host"),
            {"asyncio": asyncio, "replace": replace, "_LOGGER": logging.getLogger(__name__),
             "H264StartupCache": Mock, "ENCODER_QUEUE_SIZE": 1, "LegacyProvisioning": type(None),
             "ProtocolError": ValueError, "TransportError": OSError,
             "MissClient": SimpleNamespace(connect=self.connect)},
        )
        await fixture.start()
        self.first, self.second = self.entry.runtime_data.sessions.values()
        self.resolver = self.first.address_resolver
        self.resolver.local_addresses.return_value = [NEW]
        self.resolver.cloud_address = AsyncMock(return_value=None)
        for lens in (self.first, self.second):
            lens._provision_camera = AsyncMock(return_value=object())
            lens.on_state = Mock(wraps=lens.on_state)

    @staticmethod
    def client(host):
        return SimpleNamespace(connection=SimpleNamespace(protocol="cs2+udp", peer=host),
                               close=AsyncMock())

    def assert_recovered(self):
        self.save.assert_called_once()
        self.assertEqual(self.entry.data["devices"][0]["host"], NEW)
        self.assertEqual(self.entry.options["profiles"]["a"], {"host": NEW, "quality": "sd"})
        for lens in (self.first, self.second):
            self.assertEqual((lens.host, lens.options.host, lens.device.host), (NEW, NEW, NEW))
            self.assertEqual((lens.address_source, lens.address_updates), ("router", 1))
            lens.on_state.assert_called_once_with()

    async def test_old_handshake_cannot_replace_newer_address(self):
        pending, release = asyncio.Event(), asyncio.Event()
        stale = self.client(OLD)

        async def dial(host, _credentials, *, channel, **kwargs):
            if host == OLD and channel == 1:
                pending.set()
                await release.wait()
                return stale
            if host == OLD:
                raise OSError("old address")
            return self.client(host)

        self.connect.side_effect = dial
        async with asyncio.timeout(3):
            async with asyncio.TaskGroup() as group:
                delayed = group.create_task(self.second._connect_client(start_video=True))
                await pending.wait()
                first = await self.first._connect_client(start_video=True)
                self.assert_recovered()
                release.set()
        stale.close.assert_awaited_once()
        self.assertEqual((first.connection.peer, delayed.result().connection.peer), (NEW, NEW))
        self.assertEqual(self.connect.await_count, 4)
        self.assert_recovered()
        await self.fixture.env["_options_updated"](self.fixture.hass, self.entry)
        self.fixture.hass.config_entries.async_reload.assert_not_awaited()

    async def test_idle_lens_is_notified_and_next_connection_uses_recovered_ip(self):
        self.connect.side_effect = [OSError(), self.client(NEW), self.client(NEW)]
        await self.second._connect_client(start_video=True)
        self.assertEqual(self.first.status, "idle")
        self.assert_recovered()
        await self.first._connect_client(start_video=True)
        self.assertEqual(self.connect.await_args.args[0], NEW)
        self.assert_recovered()

    async def test_late_cloud_lookup_does_not_dial_a_superseded_address(self):
        async def late_lookup(_device):
            # The other lens recovers through the router while discovery waits.
            await self.first._connect_client(start_video=True)
            return "192.0.2.99"

        self.resolver.local_addresses.side_effect = [[], [NEW]]
        self.resolver.cloud_address.side_effect = late_lookup
        self.connect.side_effect = [OSError(), OSError(), self.client(NEW), self.client(NEW)]
        await self.second._connect_client(start_video=True)
        self.assertEqual([call.args[0] for call in self.connect.await_args_list],
                         [OLD, OLD, NEW, NEW])
        self.assert_recovered()

    async def test_pending_user_edit_wins_over_recovery(self):
        self.entry.options["profiles"]["a"]["host"] = "192.0.2.3"
        self.connect.side_effect = [OSError(), self.client(NEW)]
        await self.second._connect_client(start_video=True)
        self.save.assert_not_called()
        self.assertEqual(self.entry.options["profiles"]["a"]["host"], "192.0.2.3")
        self.assertEqual(self.first.host, OLD)
        await self.fixture.env["_options_updated"](self.fixture.hass, self.entry)
        self.fixture.hass.config_entries.async_reload.assert_awaited_once()
