"""Offline checks for Mi Home motion and person alerts; no cloud or camera accessed."""

import ast
import asyncio
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import json
from importlib import import_module
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
import unittest

from test_ipc020_horizontal_only import COMP


def rc4_drop1024(key: bytes, data: bytes) -> bytes:
    """Plain RC4 with the first 1024 bytes dropped, independent of the component."""
    s = list(range(256))
    j = 0
    for i in range(256):
        j = (j + s[i] + key[i % len(key)]) % 256
        s[i], s[j] = s[j], s[i]
    i = j = 0
    out = bytearray()
    for n in range(1024 + len(data)):
        i = (i + 1) % 256
        j = (j + s[i]) % 256
        s[i], s[j] = s[j], s[i]
        if n >= 1024:
            out.append(data[n - 1024] ^ s[(s[i] + s[j]) % 256])
    return bytes(out)


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def miot_params(method, path, data, security, nonce):
    """Xiaomi Miot's rc4_params/sha1_sign, the client known to work with this API."""
    signed = b64(hashlib.sha256(security + nonce).digest())

    def sign(values):
        parts = [method, path, *(f"{k}={v}" for k, v in values.items()), signed]
        return b64(hashlib.sha1("&".join(parts).encode()).digest())

    params = {"data": data}
    params["rc4_hash__"] = sign(params)
    params = {
        k: b64(rc4_drop1024(base64.b64decode(signed), v.encode())) for k, v in params.items()
    }
    params["signature"] = sign(params)
    params["_nonce"] = b64(nonce)
    return params


def module_parts(filename, names, env):
    """Execute only the named top-level definitions of a component file."""
    tree = ast.parse((COMP / filename).read_text())
    body = []
    for node in tree.body:
        name = getattr(node, "name", None)
        if name is None and isinstance(node, ast.Assign):
            name = getattr(node.targets[0], "id", None)
        if name in names:
            body.append(node)
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    ns = dict(env)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[future, *body], type_ignores=[])), filename, "exec"), ns)
    return ns


class SigningTests(unittest.TestCase):
    def setUp(self):
        self.encrypt = module_parts(
            "protocol/crypto.py",
            {"cloud_signature", "encrypt_cloud_request"},
            {"hashlib": hashlib, "b64": b64, "rc4_drop1024": rc4_drop1024,
             "make_nonce": lambda: b"\0" * 12},
        )["encrypt_cloud_request"]
        self.security = bytes(range(16))
        self.nonce = bytes(range(100, 112))
        self.data = json.dumps({"did": "123", "limit": 1}, separators=(",", ":"))

    def test_get_matches_miot(self):
        path = "/common/app/get/eventlist"
        values, _ = self.encrypt(self.security, path, self.data, self.nonce, method="GET")
        self.assertEqual(values, miot_params("GET", path, self.data, self.security, self.nonce))

    def test_post_default_unchanged(self):
        path = "/v2/home/device_list_page"
        values, _ = self.encrypt(self.security, path, self.data, self.nonce)
        self.assertEqual(values, miot_params("POST", path, self.data, self.security, self.nonce))


class UpdateFailed(Exception):
    pass


class FakeCoordinator:
    """Only mimic HA's success flag, data commit and entry shutdown registration."""

    __class_getitem__ = classmethod(lambda cls, _: cls)

    def __init__(self, hass, logger, *, config_entry, name, update_interval):
        self.hass = hass
        self.update_interval = update_interval
        self.last_update_success = True
        self.data = None
        self.async_update_listeners = Mock()
        config_entry.async_on_unload(self.async_shutdown)

    async def async_refresh(self):
        try:
            self.data = await self._async_update_data()
        except UpdateFailed:
            self.last_update_success = False
        else:
            self.last_update_success = True

    async def async_shutdown(self):
        pass


def load_detection(clock):
    package = ModuleType("_test_alerts")
    package.__path__ = [str(COMP)]
    protocol = ModuleType("_test_alerts.protocol")
    protocol.__path__ = [str(COMP / "protocol")]
    with patch.dict(sys.modules, {
        package.__name__: package,
        protocol.__name__: protocol,
        "_test_alerts.const": SimpleNamespace(DOMAIN="xiaomi_camera_native"),
        "_test_alerts.protocol.cloud": SimpleNamespace(CameraDevice=object, XiaomiCloud=object),
        "homeassistant.config_entries": SimpleNamespace(ConfigEntry=object),
        "homeassistant.core": SimpleNamespace(HomeAssistant=object),
        "homeassistant.util": SimpleNamespace(dt=SimpleNamespace(utcnow=clock)),
        "homeassistant.helpers.update_coordinator": SimpleNamespace(
            DataUpdateCoordinator=FakeCoordinator, UpdateFailed=UpdateFailed,
        ),
    }):
        return import_module("_test_alerts.detection")


class CoordinatorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.now = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
        self.d = load_detection(lambda: self.now)
        self.timers = []
        self.saved = Mock()
        self.a = self.camera("a")

    def later(self, delay, callback, key):
        self.assertEqual(delay, 90)
        handle = SimpleNamespace(cancel=Mock(), fire=lambda: callback(key), key=key)
        self.timers.append(handle)
        return handle

    def camera(self, name):
        return self.d.DetectionCoordinator(
            SimpleNamespace(loop=SimpleNamespace(call_later=self.later)),
            SimpleNamespace(async_on_unload=self.addAsyncCleanup),
            SimpleNamespace(camera_events=AsyncMock()),
            SimpleNamespace(name=name), 30, self.saved,
        )

    def raw(self, age=0, kind="ObjectMotion"):
        when = self.now - timedelta(seconds=age)
        return {"createTime": int(when.timestamp() * 1000), "eventType": kind}

    async def poll(self, *rows, camera=None, error=None):
        camera = camera or self.a
        camera._cloud.camera_events.return_value = rows
        camera._cloud.camera_events.side_effect = error
        await camera.async_refresh()
        self.now += timedelta(seconds=30)
        return camera.data

    def active(self, motion, person, camera=None):
        camera = camera or self.a
        self.assertEqual(camera.is_active("motion"), motion)
        self.assertEqual(camera.is_active("person"), person)

    async def test_recent_startup_alert_only_sets_timestamp(self):
        self.assertFalse(self.a.ready)
        event = await self.poll(self.raw(5, "ObjectMotion:PeopleMotion"))
        self.assertTrue(self.a.ready)
        self.assertTrue(event.person)
        self.active(False, False)
        await self.poll(self.raw(35, "Face"))
        self.active(False, False)

    async def test_empty_baseline_blocks_delayed_history(self):
        self.assertIsNone(await self.poll())
        await self.poll(self.raw(35, "Face"))
        self.active(False, False)

    async def test_other_alerts_update_last_without_false_motion_or_person(self):
        await self.poll()
        for kind in ("Sound", "BabyCry", "SurfaceNoise", "NoPeople", "NoMotion"):
            latest = await self.poll(self.raw(kind=kind))
            self.assertEqual(latest.types, (kind,))
            self.assertFalse(latest.person)
            self.active(False, False)
        self.assertIsNone(self.d.parse_event(self.raw(kind=":\t:\n")))

    async def test_non_motion_can_gain_motion_then_person_once(self):
        await self.poll()
        raw = self.raw(kind="Sound")
        await self.poll(raw)
        self.active(False, False)
        enriched = dict(raw, eventType=" Sound : objectmotion : Sound ")
        self.assertEqual((await self.poll(enriched)).types, ("Sound", "objectmotion"))
        self.active(True, False)
        await self.poll(dict(raw, eventType="PEOPLEMOTION"))
        self.active(True, True)
        self.assertEqual([t.key for t in self.timers], ["motion", "person"])

    async def test_late_upload_in_current_batch_fires_once_without_regressing_latest(self):
        await self.poll()
        newest = self.raw()
        latest = await self.poll(newest)
        late = self.raw(45, "PeopleMotion")
        self.assertEqual(await self.poll(newest, late), latest)
        self.active(True, True)
        for timer in self.timers:
            timer.fire()
        self.assertEqual(await self.poll(late, newest), latest)
        self.active(False, False)

    async def test_clock_rollback_cannot_replay_discarded_rows(self):
        await self.poll()
        old = self.raw(kind="Face")
        await self.poll(old)
        for timer in self.timers:
            timer.fire()
        self.now += timedelta(minutes=5)
        await self.poll(old)
        self.now -= timedelta(minutes=5)
        await self.poll(old)
        self.active(False, False)

    async def test_first_success_after_partial_failure_is_per_camera(self):
        b = self.camera("b")
        await self.poll()
        await self.poll(camera=b, error=self.d.XiaomiError("offline"))
        self.assertTrue(self.a.ready)
        self.assertFalse(b.ready)
        await self.poll(self.raw(6 * 3600, "Face"), camera=b)
        self.assertTrue(b.ready)
        self.active(False, False, b)
        await self.poll(self.raw())
        self.active(True, False)

    async def test_person_between_polls_and_independent_expiration(self):
        await self.poll()
        latest = await self.poll(self.raw(), self.raw(15, "Face"))
        self.assertFalse(latest.person)
        self.active(True, True)
        person = next(t for t in self.timers if t.key == "person")
        await self.poll(self.raw())
        self.active(True, True)
        person.cancel.assert_not_called()
        person.fire()
        self.active(True, False)
        self.timers[-1].fire()
        self.active(False, False)
        self.assertEqual(self.a.async_update_listeners.call_count, 2)

    async def test_same_time_tag_upgrade_only_pulses_person_once(self):
        await self.poll()
        raw = self.raw()
        await self.poll(raw)
        self.active(True, False)
        upgrade = dict(raw, eventType="ObjectMotion:PeopleMotion")
        enriched = await self.poll(upgrade, raw)
        self.assertEqual(enriched.types, ("ObjectMotion", "PeopleMotion"))
        self.active(True, True)
        self.assertEqual(len(self.timers), 2)
        for timer in self.timers:
            timer.fire()
        await self.poll(raw, upgrade)
        self.active(False, False)

    async def test_older_history_does_not_replace_or_retrigger_latest(self):
        await self.poll()
        latest = await self.poll(self.raw())
        self.timers[-1].fire()
        self.assertEqual(await self.poll(self.raw(35, "Face")), latest)
        self.active(False, False)

    async def test_tag_upgrade_after_a_newer_event(self):
        await self.poll()
        first = self.raw()
        await self.poll(first)
        latest = await self.poll(self.raw())
        self.assertEqual(await self.poll(dict(first, eventType="Face")), latest)
        self.active(True, True)

    async def test_outage_backoff_recovery_and_stale_history(self):
        await self.poll()
        await self.poll(self.raw())
        for seconds in (60, 120, 240, 480, 900, 900):
            await self.poll(error=self.d.XiaomiError("unavailable"))
            self.assertFalse(self.a.ready)
            self.assertEqual(self.a.update_interval.total_seconds(), seconds)
        self.assertTrue(self.timers[-1].cancel.called)
        self.now += timedelta(hours=8)
        await self.poll(self.raw(3600, "Face"))
        self.assertTrue(self.a.ready)
        self.assertEqual(self.a.update_interval.total_seconds(), 30)
        self.active(False, False)
        self.assertEqual(self.saved.call_count, 9)

    async def test_malformed_and_future_rows(self):
        await self.poll()
        invalid = [{"createTime": "x"}, {}, self.raw(-3600), self.raw(kind=None)]
        await self.poll(*invalid)
        self.assertFalse(self.a.ready)
        await self.poll(*invalid, self.raw())
        self.assertTrue(self.a.ready)
        self.active(True, False)

    async def test_timer_expires_while_network_read_is_stalled(self):
        await self.poll()
        await self.poll(self.raw())
        gate = asyncio.Event()
        started = asyncio.Event()

        async def stalled(*args):
            started.set()
            await gate.wait()
            return []

        self.a._cloud.camera_events.side_effect = stalled
        task = asyncio.create_task(self.a.async_refresh())
        await asyncio.wait_for(started.wait(), 1)
        self.timers[-1].fire()
        self.active(False, False)
        self.a.async_update_listeners.assert_called_once()
        gate.set()
        await task

    async def test_shutdown_cancels_both_timers_and_ignores_late_completion(self):
        await self.poll()
        await self.poll(self.raw(kind="Face"))
        self.assertEqual(len(self.timers), 2)

        async def closing(*args):
            await self.a.async_shutdown()
            return [self.raw(kind="Face")]

        await self.poll(error=closing)
        self.active(False, False)
        self.assertEqual(len(self.timers), 2)
        for timer in self.timers:
            timer.cancel.assert_called_once()
        self.assertEqual(self.saved.call_count, 2)


if __name__ == "__main__":
    unittest.main()
