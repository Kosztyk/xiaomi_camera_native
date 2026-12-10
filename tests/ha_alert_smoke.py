"""Optional Core smoke test. Run with Home Assistant and ha-ffmpeg installed.

Use a temporary HA configuration with real binary_sensor and sensor platforms.
Skip video platform dependencies and replace remote I/O. No credentials required.
"""

import asyncio
import json
import shutil
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant import bootstrap, config_entries, loader
from homeassistant.const import Platform, __version__
from homeassistant.core import HomeAssistant


async def wait_for(check):
    async with asyncio.timeout(5):
        while not check():
            await asyncio.sleep(0.01)


async def run(folder):
    from custom_components import xiaomi_camera_native as component
    from custom_components.xiaomi_camera_native import detection

    hass = HomeAssistant(folder)
    loader.async_setup(hass)
    hass.config.skip_pip = True
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await loader.async_get_custom_components(hass)
    assert await bootstrap.async_load_base_functionality(hass)
    await hass.async_start()
    gate = asyncio.Event()
    cancelled = asyncio.Event()
    offline = False
    calls = []
    events = [
        {"createTime": int(time.time() * 1000) - 5000, "eventType": "PeopleMotion"}
    ]

    async def fetch(self, device, begin, end):
        calls.append(device.did)
        try:
            await gate.wait()
        except asyncio.CancelledError:
            cancelled.set()
            raise
        if offline:
            raise component.CloudError("simulated outage")
        return events

    entry = config_entries.ConfigEntry(
        domain=component.DOMAIN,
        title="Smoke",
        unique_id="smoke",
        version=1,
        minor_version=1,
        subentries_data=[],
        source="user",
        discovery_keys=MappingProxyType({}),
        data={
            "region": "de",
            "devices": [
                {
                    "did": k,
                    "name": k,
                    "host": "127.0.0.1",
                    "model": "mxiang.camera.c301",
                }
                for k in ("Hall", "Door")
            ],
        },
        options={"profiles": {"Hall": {"alerts_enabled": True}}},
    )
    try:
        with (
            patch.object(component, "async_create_clientsession", return_value=None),
            patch.object(
                component, "PLATFORMS", [Platform.BINARY_SENSOR, Platform.SENSOR]
            ),
            patch.object(component, "async_register_frontend", AsyncMock()),
            patch.object(
                component,
                "get_ffmpeg_manager",
                return_value=SimpleNamespace(binary="ffmpeg"),
            ),
            patch.object(component.XiaomiCloud, "authenticate", AsyncMock()),
            patch.object(component.XiaomiCloud, "camera_events", fetch),
            patch.object(detection, "HOLD", timedelta(seconds=0.25)),
        ):
            await asyncio.wait_for(hass.config_entries.async_add(entry), 10)
            assert entry.state is config_entries.ConfigEntryState.LOADED, entry.state
            await wait_for(lambda: calls)
            assert calls == ["Hall"]
            assert hass.states.get("sensor.door_last_alert") is None
            (coordinator,) = entry.runtime_data.detection

            def states():
                return tuple(
                    hass.states.get("binary_sensor.hall_" + key).state
                    for key in ("motion", "person")
                )

            assert states() == ("unavailable", "unavailable")
            gate.set()
            await wait_for(lambda: states() == ("off", "off"))
            assert hass.states.get("sensor.hall_last_alert").attributes["person"]
            events[0]["createTime"] = int(time.time() * 1000)
            await coordinator.async_refresh()
            assert states() == ("on", "on")
            await wait_for(lambda: states() == ("off", "off"))
            offline = True
            await coordinator.async_refresh()
            assert states() == ("unavailable", "unavailable")
            offline = False
            await coordinator.async_refresh()
            assert states() == ("off", "off")
            events[0]["createTime"] = int(time.time() * 1000)
            await coordinator.async_refresh()
            assert states() == ("on", "on")
            calls.clear()
            gate.clear()
            assert await hass.config_entries.async_reload(entry.entry_id)
            await wait_for(lambda: calls)
            assert states() == ("unavailable", "unavailable")
            assert await asyncio.wait_for(
                hass.config_entries.async_unload(entry.entry_id), 5
            )
            assert cancelled.is_set()
            assert not coordinator.is_active("person")
            assert not coordinator.is_active("motion")
            print("PASS Home Assistant", __version__)
    finally:
        gate.set()
        await hass.async_stop(force=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        root = Path(__file__).resolve().parents[1]
        dest = Path(folder) / "custom_components"
        shutil.copytree(
            root / "custom_components",
            dest,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        manifest = dest / "xiaomi_camera_native" / "manifest.json"
        manifest.write_text(
            json.dumps({**json.loads(manifest.read_text()), "dependencies": []})
        )
        sys.path.insert(0, folder)
        asyncio.run(run(folder))
