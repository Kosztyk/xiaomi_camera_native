"""Offline checks for the per-camera profile and Mi Home alert settings."""

from dataclasses import asdict, dataclass
import ipaddress
from runpy import run_path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from test_ip029a import load_stream_options
from test_ipc020_horizontal_only import COMP, IPC020, isolated_code


@dataclass
class Device:
    did: str
    name: str = "Camera"
    model: str = IPC020
    host: str = "192.168.1.10"


class AlertOptionsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # Record form defaults and number limits without a Home Assistant install.
        defaults = {}

        def field(name, *, default):
            defaults[name] = default
            return name

        self.defaults = defaults
        vol = Mock(Required=field, Optional=field, Schema=dict)
        selector = SimpleNamespace(
            NumberSelector=lambda config: config,
            NumberSelectorConfig=dict,
            NumberSelectorMode=SimpleNamespace(BOX="box"),
        )
        env = {
            **run_path(str(COMP / "const.py")),
            "vol": vol, "selector": selector, "ipaddress": ipaddress,
            "StreamOptions": load_stream_options(),
            "asdict": asdict,
            "parse_h264_height": int, "H264_HEIGHTS": {720: "720p"},
            "EXPERIMENTAL_PAN_TILT_MODELS": {IPC020},
        }
        policy = isolated_code(
            "config_flow.py", "XiaomiCameraOptionsFlow",
            ("async_step_profile", "async_step_rediscover"), env,
        )
        self.flow = policy()
        self.flow._did = "a"
        self.flow._discovered = [Device("a"), Device("b")]
        self.flow._credentials = {}
        self.flow._original_credentials = {}
        self.flow.hass = Mock()
        self.flow.config_entry = SimpleNamespace(
            data={"devices": [asdict(d) for d in self.flow._discovered]},
            options={"profiles": {
                "a": {"height": 720, "experimental_pan_tilt": True},
                "b": {"alerts_enabled": True, "alert_interval": 180},
            }},
        )
        self.flow.async_create_entry = lambda **result: result
        self.flow.async_show_form = lambda **result: result

    async def test_quality_defaults_and_saved_choices_round_trip(self):
        entry = self.flow.config_entry
        for model, default in (
            ("xiaomi.camera.c01a01", "auto"),
            ("mxiang.camera.c301", "auto"),
            ("chuangmi.camera.046c04", "hd"),
        ):
            with self.subTest(model=model):
                entry.data["devices"][0]["model"] = model
                entry.options = {"profiles": {"a": {"height": 720}}}
                await self.flow.async_step_profile()
                self.assertEqual(self.defaults["quality"], default)
                for choice in ("hd", "2", "3", "sd", "auto"):
                    saved = await self.flow.async_step_profile({"quality": choice})
                    entry.options = saved["data"]
                    self.assertEqual(entry.options["profiles"]["a"]["quality"], choice)
                    await self.flow.async_step_profile()
                    self.assertEqual(self.defaults["quality"], choice)

    async def test_old_profile_starts_disabled_and_round_trips_independently(self):
        result = await self.flow.async_step_profile()
        self.assertIs(self.defaults["alerts_enabled"], False)
        self.assertEqual(self.defaults["alert_interval"], 30)
        limits = result["data_schema"]["alert_interval"]
        self.assertEqual((limits["min"], limits["max"], limits["step"]), (30, 300, 1))
        saved = await self.flow.async_step_profile(
            {"alerts_enabled": True, "alert_interval": 300.0}
        )
        self.flow.config_entry.options = saved["data"]
        await self.flow.async_step_profile()
        self.assertIs(self.defaults["alerts_enabled"], True)
        self.assertIs(type(self.defaults["alert_interval"]), int)
        self.assertEqual(self.defaults["alert_interval"], 300)
        self.assertIs(self.defaults["experimental_pan_tilt"], True)
        edited = await self.flow.async_step_profile({"height": "720"})
        a = edited["data"]["profiles"]["a"]
        self.assertEqual((a["alerts_enabled"], a["alert_interval"]), (True, 300))
        disabled = await self.flow.async_step_profile({"alerts_enabled": False})
        profiles = disabled["data"]["profiles"]
        self.assertIs(profiles["a"]["alerts_enabled"], False)
        self.assertEqual(profiles["a"]["alert_interval"], 300)
        self.assertEqual(profiles["b"], {"alerts_enabled": True, "alert_interval": 180})

    async def test_only_ipc020_retains_experimental_options(self):
        for model in (IPC020, "chuangmi.camera.ipc019", "chuangmi.camera.ipc019e", "chuangmi.camera.046c04"):
            with self.subTest(model=model):
                self.flow.config_entry.data["devices"][0]["model"] = model
                result = await self.flow.async_step_profile()
                fields = {key for key in result["data_schema"] if key.startswith("experimental_")}
                expected = {"experimental_legacy_tutk", "experimental_pan_tilt"} if model == IPC020 else set()
                self.assertEqual(fields, expected)

    async def test_ipc019_profile_save_retires_only_beta_switches(self):
        entry = self.flow.config_entry
        entry.data["devices"][0]["model"] = "chuangmi.camera.ipc019"
        entry.options["discovery_revision"] = 3
        profile = {
            "host": "192.0.2.10", "auto_update_ip": False, "height": 720,
            "quality": "sd", "transport": "tcp", "alerts_enabled": True, "alert_interval": 180,
        }
        for lan, movement in ((True, False), (True, True), (False, True), (False, False)):
            with self.subTest(lan=lan, movement=movement):
                old = {**profile, "experimental_miss_tutk": lan, "experimental_ipc019_ptz": movement}
                entry.options["profiles"]["a"] = dict(old)
                await self.flow.async_step_profile()
                self.assertEqual(self.defaults["transport"], "tcp")
                self.assertEqual(self.defaults["quality"], "sd")
                saved = await self.flow.async_step_profile({"height": "1080"})
                self.assertEqual(entry.options["profiles"]["a"], old)
                self.assertEqual(saved["data"]["profiles"]["a"], {**profile, "height": 1080})
                self.assertEqual(saved["data"]["profiles"]["b"], entry.options["profiles"]["b"])
                self.assertEqual(saved["data"]["discovery_revision"], 3)

    async def test_interval_bounds_and_whole_seconds(self):
        for invalid in (29, 301, 30.5, None, float("nan")):
            with self.subTest(invalid=invalid):
                result = await self.flow.async_step_profile({"alert_interval": invalid})
                self.assertEqual(result["errors"], {"alert_interval": "invalid_alert_interval"})
        result = await self.flow.async_step_profile({"alert_interval": 30})
        self.assertEqual(result["data"]["profiles"]["a"]["alert_interval"], 30)

    async def test_rediscovery_preserves_only_retained_profiles(self):
        result = await self.flow.async_step_rediscover({"cameras": ["b"]})
        self.assertEqual(result["data"]["profiles"], {
            "b": {"alerts_enabled": True, "alert_interval": 180}
        })
        update = self.flow.hass.config_entries.async_update_entry
        update.assert_called_once()
        self.assertEqual(update.call_args.kwargs["options"], result["data"])
        self.assertEqual(update.call_args.kwargs["data"]["devices"][0]["did"], "b")


class FlowLifecycleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = Mock()
        self.create = Mock(return_value=self.session)
        self.cloud = Mock(session=self.session, authenticate=AsyncMock(),
                          devices=AsyncMock(return_value=[Device("a")]))
        self.cloud.credentials.persistent.return_value = {
            "user_id": "test", "service_token": "discovery", "security": "discovery-key"
        }
        self.env = {
            **run_path(str(COMP / "const.py")),
            "asdict": asdict, "callback": lambda fn: fn,
            "async_create_clientsession": self.create,
            "DummyCookieJar": Mock(), "XiaomiCloud": Mock(return_value=self.cloud),
            "config_entries": SimpleNamespace(ConfigEntryState=SimpleNamespace(LOADED="loaded")),
            "vol": Mock(), "cv": Mock(), "_choices": Mock(),
        }
        self.entry = SimpleNamespace(
            data={"region": "de", "user_id": "test", "service_token": "old",
                  "security": "old-key", "devices": []},
            options={}, unique_id="test:de", entry_id="test", state="loaded",
        )

    def login(self):
        policy = isolated_code(
            "config_flow.py", "XiaomiCameraConfigFlow",
            ("__init__", "_client", "async_remove", "_authenticated"), self.env,
        )
        flow = policy()
        flow.hass = Mock()
        flow.async_abort = Mock()
        flow._reauth_entry = self.entry
        flow._client("de")
        return flow

    def options(self):
        policy = isolated_code(
            "config_flow.py", "XiaomiCameraOptionsFlow",
            ("__init__", "async_step_rediscover"), self.env,
        )
        flow = policy()
        flow.hass = Mock()
        flow.config_entry = self.entry
        flow.async_show_form = Mock()
        flow.async_create_entry = lambda **result: result
        return flow

    async def test_discovery_cannot_overwrite_newer_credentials(self):
        flow = self.options()
        await flow.async_step_rediscover()
        self.entry.data = dict(self.entry.data, service_token="poll", security="poll-key")
        await flow.async_step_rediscover({"cameras": ["a"]})
        update = flow.hass.config_entries.async_update_entry
        update.assert_called_once()
        data = update.call_args.kwargs["data"]
        self.assertEqual((data["service_token"], data["security"]), ("poll", "poll-key"))
        self.assertFalse(self.create.call_args.kwargs["auto_cleanup"])
        self.session.detach.assert_called_once()

    async def test_discovery_can_persist_own_rotation(self):
        flow = self.options()
        await flow.async_step_rediscover()
        await flow.async_step_rediscover({"cameras": ["a"]})
        data = flow.hass.config_entries.async_update_entry.call_args.kwargs["data"]
        self.assertEqual(data["service_token"], "discovery")
        self.assertEqual(data["security"], "discovery-key")

    async def test_reauth_schedules_only_when_listener_will_not_reload(self):
        for state, changed, explicit in (
            ("loaded", True, False), ("loaded", False, True), ("setup_error", True, True)
        ):
            with self.subTest(state=state, changed=changed):
                flow = self.login()
                self.entry.state = state
                manager = flow.hass.config_entries
                manager.async_update_entry.return_value = changed
                await flow._authenticated()
                manager.async_update_entry.assert_called_once()
                self.assertEqual(manager.async_schedule_reload.call_count, int(explicit))
                flow.async_abort.assert_called_once_with(reason="reauth_successful")

    async def test_wrong_account_rejected_without_writes(self):
        flow = self.login()
        self.entry.unique_id = "other:de"
        await flow._authenticated()
        flow.async_abort.assert_called_once_with(reason="wrong_account")
        flow.hass.config_entries.async_update_entry.assert_not_called()
        flow.hass.config_entries.async_schedule_reload.assert_not_called()

    async def test_login_cleanup_on_flow_removal_is_idempotent(self):
        flow = self.login()
        flow._challenge = object()
        self.assertFalse(self.create.call_args.kwargs["auto_cleanup"])
        flow.async_remove()
        flow.async_remove()
        self.session.detach.assert_called_once()
        self.assertIsNone(flow._cloud)
        self.assertIsNone(flow._challenge)
