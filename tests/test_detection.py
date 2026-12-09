"""Offline checks for Mi Home motion and person alerts; no cloud or camera accessed."""

import ast
import asyncio
import base64
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import logging
from types import SimpleNamespace
import unittest

from test_ipc020_horizontal_only import COMP, isolated_code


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


def _detection():
    return module_parts(
        "detection.py",
        {"HOLD", "LOOKBACK", "PERSON_TAGS", "CameraEvent", "parse_event", "is_active"},
        {"dataclass": dataclass, "datetime": datetime, "timedelta": timedelta,
         "timezone": timezone},
    )


class EventTests(unittest.TestCase):
    def setUp(self):
        self.d = _detection()
        self.now = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)

    def event(self, kind, seconds_ago=0):
        created = self.now - timedelta(seconds=seconds_ago)
        return self.d["parse_event"](
            {"createTime": int(created.timestamp() * 1000), "eventType": kind}, self.now
        )

    def test_person_types(self):
        self.assertTrue(self.event("ObjectMotion:PeopleMotion").person)
        self.assertTrue(self.event("Face").person)
        self.assertFalse(self.event("ObjectMotion").person)
        self.assertFalse(self.event("Default").person)

    def test_bad_event_ignored(self):
        self.assertIsNone(self.d["parse_event"]({"eventType": "ObjectMotion"}, self.now))
        self.assertIsNone(self.d["parse_event"]({"createTime": "x"}, self.now))

    def test_sensors_hold_then_clear(self):
        active = self.d["is_active"]
        motion = self.event("ObjectMotion")
        self.assertTrue(active(motion, self.now))
        self.assertFalse(active(motion, self.now, person=True))
        self.assertFalse(active(motion, self.now + self.d["HOLD"]))
        self.assertTrue(active(self.event("PeopleMotion"), self.now, person=True))
        self.assertFalse(active(None, self.now))


class CoordinatorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        d = _detection()
        self.d = d
        self.now = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)

        class XiaomiError(Exception):
            pass

        class UpdateFailed(Exception):
            pass

        self.XiaomiError, self.UpdateFailed = XiaomiError, UpdateFailed
        Policy = isolated_code(
            "detection.py", "DetectionCoordinator", ("_async_update_data",),
            {**d, "dt_util": SimpleNamespace(utcnow=lambda: self.now),
             "XiaomiError": XiaomiError, "UpdateFailed": UpdateFailed,
             "_LOGGER": logging.getLogger("test")},
        )
        self.replies = {}
        outer = self

        class Cloud:
            async def camera_events(self, device, begin, end, limit=1):
                reply = outer.replies[device.did]
                if isinstance(reply, Exception):
                    raise reply
                return reply

        self.coordinator = Policy()
        self.coordinator.cloud = Cloud()
        self.coordinator.devices = [SimpleNamespace(did="a", name="Hall"),
                                    SimpleNamespace(did="b", name="Door")]
        self.coordinator.data = None

    def raw(self, minutes_ago, kind="ObjectMotion"):
        created = self.now - timedelta(minutes=minutes_ago)
        return [{"createTime": int(created.timestamp() * 1000), "eventType": kind}]

    async def poll(self):
        self.coordinator.data = await self.coordinator._async_update_data()
        return self.coordinator.data

    async def test_old_alert_at_start_up_stays_off(self):
        self.replies = {"a": self.raw(10), "b": []}
        data = await self.poll()
        self.assertFalse(self.d["is_active"](data["a"], self.now))
        self.assertIsNone(data["b"])

    async def test_new_alert_turns_on_and_repeat_keeps_first_seen(self):
        self.replies = {"a": self.raw(10), "b": []}
        await self.poll()
        self.now += timedelta(seconds=30)
        self.replies["a"] = self.raw(0, "ObjectMotion:PeopleMotion")
        data = await self.poll()
        self.assertTrue(self.d["is_active"](data["a"], self.now, person=True))
        seen = data["a"].seen
        self.now += timedelta(seconds=120)
        data = await self.poll()
        self.assertEqual(data["a"].seen, seen)
        self.assertFalse(self.d["is_active"](data["a"], self.now))

    async def test_one_camera_failing_keeps_its_last_alert(self):
        self.replies = {"a": self.raw(10), "b": self.raw(5)}
        first = await self.poll()
        self.replies["b"] = self.XiaomiError("offline")
        data = await self.poll()
        self.assertEqual(data["b"], first["b"])

    async def test_all_cameras_failing_marks_update_failed(self):
        self.replies = {"a": self.XiaomiError("x"), "b": self.XiaomiError("y")}
        with self.assertRaises(self.UpdateFailed):
            await self.poll()


if __name__ == "__main__":
    unittest.main()
