"""Dependency-free regression tests for hardware-verified PTZ models.

Extract only the pure policy function and data class into an isolated AST
namespace; installing Home Assistant is not required to run these checks.
"""

import ast
import json
import unittest
from dataclasses import dataclass
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]
COMP = ROOT / "custom_components/xiaomi_camera_native"
MI_360_2K_PRO = "chuangmi.camera.021a04"
MI_360_1080P = "chuangmi.camera.046a01"
PTZ_SE_PLUS = "chuangmi.camera.026c02"
C700 = "chuangmi.camera.081ae2"
IPC013D = "chuangmi.camera.ipc013d"
IPC019 = "chuangmi.camera.ipc019"
VERIFIED = {
    "chuangmi.camera.029a02",
    MI_360_2K_PRO,
    "chuangmi.camera.ip029a",
    PTZ_SE_PLUS,
    MI_360_1080P,
    "chuangmi.camera.046c04",
    "mxiang.camera.c301",
    "xiaomi.camera.c01a01",
    "chuangmi.camera.060a02",
    "chuangmi.camera.079ae2",
    C700,
    IPC013D,
    IPC019,
}
EXPERIMENTAL = {"chuangmi.camera.ipc020"}


def _policy():
    module = ast.parse((COMP / "protocol/miss.py").read_text())
    wanted = ("PAN_TILT_MODELS", "EXPERIMENTAL_PAN_TILT_MODELS", "PAN_TILT_OPERATIONS")
    nodes = [
        node
        for node in module.body
        if (
            isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id in wanted for target in node.targets)
        )
        or (isinstance(node, ast.FunctionDef) and node.name == "pan_tilt_supported")
    ]
    code = compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])), "miss-policy", "exec")
    namespace = {}
    exec(code, namespace)
    return namespace


def load_stream_options():
    """Run the actual profile parser without importing Home Assistant or crypto."""
    module = ast.parse((COMP / "protocol/session.py").read_text())
    module.body = [
        node for node in module.body
        if getattr(node, "module", None) == "__future__"
        or getattr(node, "name", None) in {"StreamOptions", "parse_h264_height"}
        or (isinstance(node, ast.Assign) and any(
            getattr(target, "id", None) == "H264_HEIGHTS" for target in node.targets
        ))
    ]
    namespace = {"dataclass": dataclass}
    exec(compile(module, "stream-options", "exec"), namespace)
    return namespace["StreamOptions"]


class Ip029aTests(unittest.TestCase):
    def test_verified_models_and_one_opt_in_test_model(self):
        ns = _policy()
        self.assertEqual(ns["PAN_TILT_MODELS"], VERIFIED)
        self.assertEqual(ns["EXPERIMENTAL_PAN_TILT_MODELS"], EXPERIMENTAL)
        self.assertEqual(ns["PAN_TILT_OPERATIONS"], {"left": 1, "right": 2, "up": 3, "down": 4})

    def test_verified_models_have_ptz_by_default(self):
        allow = _policy()["pan_tilt_supported"]
        for model in VERIFIED:
            for old_switch in (False, True, "true", 1):
                self.assertTrue(allow(model, experimental_enabled=old_switch))
        for model in (
            "", "random.camera", "chuangmi.camera.ipc019e", "chuangmi.camera.039c01",
            "chuangmi.camera.ip026c", "chuangmi.camera.026c01", "chuangmi.camera.026c02x",
            "chuangmi.camera.081ae1", "chuangmi.camera.081ae2x", "chuangmi.camera.81ac1",
            "chuangmi.camera.ipc013", "chuangmi.camera.ipc013dx",
            "chuangmi.camera.075ae1", "mxiang.camera.mod13",
        ):
            with self.subTest(model=model):
                self.assertFalse(allow(model))
                self.assertFalse(allow(model, experimental_enabled=True))

    def test_cameras_use_the_consumer_model_name(self):
        consts = run_path(str(COMP / "const.py"))
        model_names = consts["TARGET_MODELS"]
        self.assertEqual(model_names[PTZ_SE_PLUS], "Xiaomi Smart Camera PTZ Version SE+ (China)")
        self.assertEqual(model_names[MI_360_1080P], "Mi 360° Camera (1080p)")
        self.assertEqual(model_names[MI_360_2K_PRO], "Mi 360 Home Security Camera 2K Pro")
        self.assertEqual(model_names["chuangmi.camera.060a02"], "IMILAB C22")
        self.assertEqual(model_names["chuangmi.camera.075ae1"], "Xiaomi Outdoor Camera CW100 Dual")
        self.assertEqual(model_names["chuangmi.camera.079ae2"], "Xiaomi Smart Camera C701")
        self.assertEqual(model_names[C700], "Xiaomi Smart Camera C700")
        self.assertEqual(model_names[IPC019], "Xiaomi Smart Camera PTZ (ipc019)")
        self.assertEqual(model_names[IPC013D], "Xiaomi Mijia Smart IP Camera H.265 1080P")
        self.assertEqual(model_names["xiaomi.camera.c01a01"], "Xiaomi Smart Camera C300")
        self.assertIn("chuangmi.camera.075ae1", consts["DUAL_LENS_MODELS"])

    def test_profile_opt_in_defaults_off_and_persists_boolean(self):
        options = load_stream_options()
        self.assertIs(options.from_profile({}).experimental_pan_tilt, False)
        self.assertIs(options.from_profile({"experimental_pan_tilt": True}).experimental_pan_tilt, True)
        self.assertIs(options.from_profile({"experimental_pan_tilt": False}).experimental_pan_tilt, False)

    def test_options_switch_hidden_for_promoted_ip029a(self):
        # The flow includes the field only when the camera model is in the
        # opt-in allowlist. Existing stored values are harmless.
        flow = (COMP / "config_flow.py").read_text()
        self.assertIn('if device["model"] in EXPERIMENTAL_PAN_TILT_MODELS:', flow)
        self.assertIn('"experimental_pan_tilt", default=current["experimental_pan_tilt"]', flow)
        self.assertNotIn("chuangmi.camera.ip029a", _policy()["EXPERIMENTAL_PAN_TILT_MODELS"])
        session = (COMP / "protocol/session.py").read_text()
        self.assertIn('experimental_enabled=self.options.experimental_pan_tilt', session)
        for p in (COMP / "strings.json", COMP / "translations/en.json"):
            labels = json.loads(p.read_text())
            self.assertIn("experimental_pan_tilt", labels["options"]["step"]["profile"]["data"])

    def test_hardware_verification_report_scope(self):
        report = (ROOT / "docs/PTZ_HARDWARE_VERIFICATION_2026-11-12_ip029a.md").read_text()
        self.assertIn("Home Assistant **2026.11.1**", report)
        self.assertIn("v0.3.11", report)
        self.assertIn("one camera", report.lower())
        self.assertIn("second camera", report.lower())
        self.assertIn("not independently", report.lower())

    def test_c701_hardware_verification_report_scope(self):
        report = (ROOT / "docs/PTZ_HARDWARE_VERIFICATION_2026-12-13_079ae2.md").read_text()
        self.assertIn("chuangmi.camera.079ae2", report)
        self.assertIn("5.3.2_0827", report)
        self.assertIn("cs2+tcp", report.lower())
        self.assertIn("two cameras", report.lower())
        self.assertIn("not independently", report.lower())

    def test_c300_hardware_verification_report_scope(self):
        report = (ROOT / "docs/PTZ_HARDWARE_VERIFICATION_2026-12-16_c01a01.md").read_text()
        self.assertIn("xiaomi.camera.c01a01", report)
        self.assertIn("cs2+tcp", report.lower())
        self.assertIn("original", report.lower())
        self.assertIn("one camera", report.lower())
        self.assertIn("not independently", report.lower())


if __name__ == "__main__":
    unittest.main()
