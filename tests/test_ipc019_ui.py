"""IPC019-only diagnostic fields in the camera state and HA diagnostics."""

import asyncio
import json
from runpy import run_path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from test_ip029a import load_stream_options
from test_ipc020_horizontal_only import COMP, isolated_code


class Ipc019DiagnosticsTests(unittest.IsolatedAsyncioTestCase):
    def test_setup_strings_drop_ipc019_beta_switches(self):
        for path in (COMP / "strings.json", COMP / "translations/en.json"):
            with self.subTest(path=path):
                data = json.loads(path.read_text())
                profile = data["options"]["step"]["profile"]
                for key in ("experimental_miss_tutk", "experimental_ipc019_ptz"):
                    self.assertNotIn(key, profile["data"])
                    self.assertNotIn(key, profile["data_description"])
                self.assertIn("experimental_legacy_tutk", profile["data"])
                self.assertIn("experimental_pan_tilt", profile["data"])

    async def test_only_safe_fields_are_shared_and_only_for_exact_ipc019(self):
        env = run_path(str(COMP / "const.py"))
        env["ipc019_attributes"] = isolated_code("diagnostics.py", None, ("ipc019_attributes",), env)
        diagnostics = isolated_code(
            "diagnostics.py", None, ("async_get_config_entry_diagnostics",), env
        )
        camera_type = isolated_code(
            "camera.py", "NativeXiaomiCamera", ("extra_state_attributes",), env
        )
        session_type = isolated_code(
            "protocol/session.py", "CameraSession", ("__init__",),
            {"asyncio": asyncio, "H264StartupCache": Mock, "ENCODER_QUEUE_SIZE": 1},
        )
        model = "chuangmi.camera.ipc019"
        self.assertEqual(env["TARGET_MODELS"][model], "Xiaomi Smart Camera PTZ (ipc019)")
        device = SimpleNamespace(model=model, did="private-id", host="192.0.2.1")
        options = load_stream_options().from_profile({}, model=model)
        session = session_type(None, device, options)
        session.supports_pan_tilt = session.pan_tilt_ready = True
        session.pan_tilt_experimental = False
        session.supported_pan_tilt_directions = ("left", "right", "up", "down")
        session._client = SimpleNamespace(uid="private-uid", signature="private-signature")
        session.miss_vendor = "tutk"
        session.miss_tutk_stage = "receiving_video"
        session.miss_tutk_sdk = "TUTK/25"
        session.miss_tutk_dropped_packets = 3
        session.miss_tutk_malformed_packets = 1

        camera = camera_type()
        camera._session = session
        camera._fast_snapshot_enabled = True
        camera._last_snapshot_error = None
        entry = SimpleNamespace(
            data={"region": "de", "pass_token": "private-token"},
            runtime_data=SimpleNamespace(sessions={device.did: session}),
        )
        expected = {
            "miss_vendor": "tutk", "miss_tutk_stage": "receiving_video", "miss_tutk_sdk": "TUTK/25",
            "miss_tutk_dropped_packets": 3, "miss_tutk_malformed_packets": 1,
        }
        for current in (model, "chuangmi.camera.ipc019e"):
            device.model = current
            result = await diagnostics(None, entry)
            for view in (camera.extra_state_attributes, result["cameras"][0]):
                actual = {k: v for k, v in view.items() if k.startswith(("experimental_", "miss_"))}
                self.assertEqual(actual, expected if current == model else {})
                if current == model:
                    self.assertIs(view["pan_tilt_supported"], True)
                    self.assertIs(view["pan_tilt_ready"], True)
                    self.assertIs(view["pan_tilt_experimental"], False)
                    self.assertEqual(view["pan_tilt_directions"], ["left", "right", "up", "down"])
                self.assertNotIn("private-", json.dumps(view))
