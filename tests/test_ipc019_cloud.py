"""Offline tests for Xiaomi's per-connection MISS transport selection."""

import unittest
from unittest.mock import AsyncMock, Mock

from test_ipc020_recovery import load_cloud


class MissVendorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.module = load_cloud()
        self.cloud = self.module.XiaomiCloud(None, "de")
        self.device = self.module.CameraDevice("123", "Camera", "chuangmi.camera.ipc019", "192.0.2.1")
        self.vendor = Mock()
        self.offer = {
            "vendor": {"vendor": 1, "vendor_params": {"p2p_id": "SECRET_UID"}},
            "public_key": "aa" * 32,
            "sign": "SECRET_SIGNATURE",
        }
        self.cloud.request = AsyncMock(return_value=self.offer)

    async def test_automatic_selection_keeps_cs2_when_offered_and_does_not_reuse_uid(self):
        cs2 = {**self.offer, "vendor": {"vendor": 4}}
        self.cloud.request.side_effect = [self.offer, cs2, cs2]
        first = await self.cloud.provision(self.device, on_vendor=self.vendor)
        self.assertIsInstance(first, self.module.Provisioning)
        self.assertEqual((first.vendor, first.uid), ("tutk", "SECRET_UID"))
        self.assertNotIn("SECRET", repr(first))
        self.vendor.assert_called_once_with("tutk")
        self.cloud.request.assert_awaited_once_with(
            "/v2/device/miss_get_vendor",
            {"app_pubkey": first.public.hex(), "did": "123", "support_vendors": "TUTK_CS2_MTP"},
        )
        self.vendor.reset_mock()
        second = await self.cloud.provision(self.device, on_vendor=self.vendor)
        self.assertEqual((second.vendor, second.uid), ("cs2", ""))
        self.vendor.assert_called_once_with("cs2")
        self.assertEqual((await self.cloud.provision(self.device)).vendor, "cs2")

    async def test_tutk_automatic_for_exact_model_only(self):
        result = await self.cloud.provision(self.device)
        self.assertEqual((result.vendor, result.uid), ("tutk", "SECRET_UID"))
        for model in ("chuangmi.camera.ipc019e", "chuangmi.camera.ipc020", "mxiang.camera.c301"):
            self.device.model = model
            with self.assertRaisesRegex(self.module.ProtocolError, "unsupported model"):
                await self.cloud.provision(self.device)
        self.assertEqual(self.cloud.request.await_count, 4)
        for call in self.cloud.request.await_args_list:
            self.assertEqual(call.args[0], "/v2/device/miss_get_vendor")

    async def test_invalid_or_unsupported_vendor_never_exposes_response(self):
        for code, label in (
            (True, "invalid"), (4.0, "invalid"), (["SECRET"], "invalid"),
            ("SECRET", "invalid"), (None, "invalid"), (3, "agora"), (6, "mtp"), (99, "other"),
        ):
            with self.subTest(code=code):
                self.vendor.reset_mock()
                self.offer["vendor"]["vendor"] = code
                with self.assertRaises(self.module.ProtocolError) as error:
                    await self.cloud.provision(self.device, on_vendor=self.vendor)
                self.vendor.assert_called_once_with(label)
                self.assertNotIn("SECRET", str(error.exception))
        for bad in (None, {}, {"vendor": []}):
            self.cloud.request.return_value = bad
            with self.assertRaises(self.module.ProtocolError):
                await self.cloud.provision(self.device, on_vendor=self.vendor)
            self.vendor.assert_called_with("invalid")

    async def test_tutk_requires_bounded_visible_uid_and_miss_credentials(self):
        params = self.offer["vendor"]["vendor_params"]
        for invalid in (None, {}, "SECRET", []):
            self.offer["vendor"]["vendor_params"] = invalid
            with self.assertRaisesRegex(self.module.ProtocolError, "invalid MISS TUTK identifier"):
                await self.cloud.provision(self.device)
        self.offer["vendor"]["vendor_params"] = params
        for uid in (None, 42, "", "SECRET\n", "SECRET\x00", "A B", "ä", "x" * 37):
            params["p2p_id"] = uid
            with self.assertRaisesRegex(self.module.ProtocolError, "invalid MISS TUTK identifier"):
                await self.cloud.provision(self.device)
        params["p2p_id"] = "x" * 36
        self.assertEqual((await self.cloud.provision(self.device)).uid,
                         params["p2p_id"])
        for bad in ({"sign": None}, {"sign": " "}, {"sign": "x" * 513}, {"sign": "SECRET\n"},
                    {"public_key": "aa" * 31}, {"public_key": "SECRET"}):
            self.cloud.request.return_value = {**self.offer, **bad}
            with self.assertRaisesRegex(self.module.ProtocolError, "invalid camera session keys"):
                await self.cloud.provision(self.device)

    async def test_cloud_failure_does_not_probe_legacy(self):
        self.cloud.request.side_effect = self.module.CloudError("unavailable", code=-6)
        with self.assertRaises(self.module.CloudError):
            await self.cloud.provision(self.device, on_vendor=self.vendor)
        self.cloud.request.assert_awaited_once()
        self.vendor.assert_not_called()
