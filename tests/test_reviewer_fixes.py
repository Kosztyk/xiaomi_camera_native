"""Offline checks for HACS reviewer findings; no hardware accessed."""
import ast
import json
import unittest
from pathlib import Path

from test_ip029a import C700, IPC013D, IPC019, MI_360_2K_PRO, MI_360_1080P, PTZ_SE_PLUS, VERIFIED

ROOT = Path(__file__).resolve().parents[1]
COMP = ROOT / "custom_components/xiaomi_camera_native"

class ReviewerTests(unittest.TestCase):
    def test_pan_tilt_allowlist_matches_verified_models(self):
        module = ast.parse((COMP / "protocol/miss.py").read_text())
        nodes = [stmt.value for stmt in module.body if isinstance(stmt, ast.Assign)
                 if any(isinstance(t, ast.Name) and t.id=="PAN_TILT_MODELS" for t in stmt.targets)]
        self.assertEqual(len(nodes), 1)
        self.assertEqual(ast.literal_eval(nodes[0].args[0]), VERIFIED)

    def test_translations(self):
        strings = json.loads((COMP / "strings.json").read_text())
        english = json.loads((COMP / "translations/en.json").read_text())
        self.assertEqual(strings, english)
        self.assertEqual(english["options"]["step"]["profile"]["data"]["auto_update_ip"],
                         "Automatically update camera IP")

    def test_component_has_no_debug_log_calls(self):
        for path in COMP.rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                    self.assertNotEqual(node.func.attr, "debug", f"{path.name}:{node.lineno}")

    def test_versions(self):
        manifest = json.loads((COMP / "manifest.json").read_text())
        version = manifest["version"]
        self.assertEqual(version, "0.3.26")
        self.assertIn(f'VERSION = "{version}"', (COMP / "const.py").read_text())
        self.assertIn('camera-controls.js?v={VERSION}', (COMP / "frontend.py").read_text())
        workflow = (ROOT / ".github/workflows/release.yml").read_text()
        self.assertRegex(version, r"^[0-9]+[.][0-9]+[.][0-9]+$")
        self.assertIn(f'[[ "$VERSION" == "{version}" ]] || exit 0', workflow)
        self.assertIn(f'RELEASE_NOTES_{version}.md', workflow)
        self.assertTrue((ROOT / f"RELEASE_NOTES_{version}.md").is_file())
        self.assertIn(f"Xiaomi Camera Native {version}", (COMP / "NOTICE").read_text())

    def test_license_and_test_evidence(self):
        root_license = (ROOT / "License").read_text()
        self.assertEqual(root_license, (COMP / "LICENSE").read_text())
        self.assertIn("Copyright (c) 2026 Kosztyk", root_license)
        self.assertIn("Copyright (c) 2022 Alexey Khit", root_license)
        report = (ROOT / "docs/PTZ_HARDWARE_VERIFICATION_2026-10-24.md").read_text()
        ip029a_report = (ROOT / "docs/PTZ_HARDWARE_VERIFICATION_2026-11-12_ip029a.md").read_text()
        self.assertIn("one camera", ip029a_report.lower())
        report_060a02 = (ROOT / "docs/PTZ_HARDWARE_VERIFICATION_2026-11-29_060a02.md").read_text()
        self.assertIn("one camera", report_060a02.lower())
        report_079ae2 = (ROOT / "docs/PTZ_HARDWARE_VERIFICATION_2026-12-13_079ae2.md").read_text()
        self.assertIn("two cameras", report_079ae2.lower())
        report_c01a01 = (ROOT / "docs/PTZ_HARDWARE_VERIFICATION_2026-12-16_c01a01.md").read_text()
        self.assertIn("one camera", report_c01a01.lower())
        report_046a01 = (ROOT / "docs/PTZ_HARDWARE_VERIFICATION_2026-12-16_046a01.md").read_text()
        self.assertIn("MJSXJ10CM", report_046a01)
        self.assertIn("4.5.6_0448", report_046a01)
        self.assertIn("one camera", report_046a01.lower())
        self.assertIn("https://github.com/Kosztyk/xiaomi_camera_native/issues/12", report_046a01)
        report_026c02 = (ROOT / "docs/PTZ_HARDWARE_VERIFICATION_2026-12-24_026c02.md").read_text()
        self.assertIn("4.6.0_0445", report_026c02)
        self.assertIn("one camera", report_026c02.lower())
        self.assertIn("https://github.com/Kosztyk/xiaomi_camera_native/issues/13#issuecomment-8040393036",
                      report_026c02)
        validation = (ROOT / "VALIDATION.md").read_text()
        issue_14 = (ROOT / "docs/CAMERA_REPORT_2026-12-26_issue_14.md").read_text()
        self.assertIn("https://github.com/Kosztyk/xiaomi_camera_native/issues/14", issue_14)
        for model in (C700, "chuangmi.camera.075ae1", "mxiang.camera.mod13"):
            self.assertIn(model, issue_14)
            self.assertIn(model, validation)
        report_ipc013d = (ROOT / "docs/PTZ_HARDWARE_VERIFICATION_2026-12-29_ipc013d.md").read_text()
        self.assertIn("CMSXJ13B", report_ipc013d)
        self.assertIn("4.3.4_0509", report_ipc013d)
        self.assertIn("https://github.com/Kosztyk/xiaomi_camera_native/pull/15#issuecomment-8173856554",
                      report_ipc013d)
        self.assertIn(IPC013D, validation)
        report_ipc019 = (ROOT / "docs/IPC019.md").read_text()
        self.assertIn("4.3.9_0445", report_ipc019)
        for comment in ("8216944798", "8217001104"):
            self.assertIn(f"https://github.com/Kosztyk/xiaomi_camera_native/issues/16#issuecomment-{comment}",
                          report_ipc019)
        self.assertIn(IPC019, validation)

        # New models need their own evidence. The October report covers three cameras.
        evidence = {
            "chuangmi.camera.029a02": report,
            "chuangmi.camera.046c04": report,
            "mxiang.camera.c301": report,
            "chuangmi.camera.ip029a": ip029a_report,
            MI_360_2K_PRO: validation,
            "chuangmi.camera.060a02": report_060a02,
            "chuangmi.camera.079ae2": report_079ae2,
            "xiaomi.camera.c01a01": report_c01a01,
            MI_360_1080P: report_046a01,
            PTZ_SE_PLUS: report_026c02,
            C700: issue_14,
            IPC013D: report_ipc013d,
            IPC019: report_ipc019,
        }
        self.assertEqual(set(evidence), VERIFIED)
        for model, document in evidence.items():
            with self.subTest(model=model):
                self.assertIn(model, document)

        self.assertIn(PTZ_SE_PLUS, validation)
        self.assertIn("https://github.com/Kosztyk/xiaomi_camera_native/issues/13", validation)
        self.assertIn("chuangmi.camera.060a02", validation)
        self.assertIn("chuangmi.camera.079ae2", validation)
        self.assertIn("xiaomi.camera.c01a01", validation)
        self.assertIn("chuangmi.camera.046a01", validation)
        self.assertIn("https://github.com/Kosztyk/xiaomi_camera_native/issues/12", validation)
        self.assertIn("https://github.com/Kosztyk/xiaomi_camera_native/issues/7", validation)

if __name__ == "__main__":
    unittest.main()
