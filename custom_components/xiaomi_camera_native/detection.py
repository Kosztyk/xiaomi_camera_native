"""Motion and person alerts from Mi Home's cloud event list.

The camera uploads an alert when its motion detection (Mi Home's home
monitoring) sees something. Alerts arrive with the cloud's delay, and the camera
sends at most one per alarm interval, which is set in the Mi Home app.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .protocol.cloud import CameraDevice, XiaomiCloud
from .protocol.errors import XiaomiError

_LOGGER = logging.getLogger(__name__)

POLL_INTERVAL = timedelta(seconds=30)
# Longer than one poll, so a new alert is always visible for at least one update.
HOLD = timedelta(seconds=90)
LOOKBACK = timedelta(days=1)
PERSON_TAGS = ("People", "Face")


@dataclass(frozen=True)
class CameraEvent:
    time: datetime
    types: tuple[str, ...]
    # When this integration first saw the alert; drives the on/off sensors.
    seen: datetime

    @property
    def person(self) -> bool:
        return any(tag in kind for kind in self.types for tag in PERSON_TAGS)


def parse_event(raw: dict, seen: datetime) -> CameraEvent | None:
    try:
        created = datetime.fromtimestamp(int(raw["createTime"]) / 1000, timezone.utc)
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return None
    types = tuple(t for t in str(raw.get("eventType") or "").split(":") if t)
    return CameraEvent(created, types, seen)


def is_active(event: CameraEvent | None, now: datetime, person: bool = False) -> bool:
    if event is None or (person and not event.person):
        return False
    return now - event.seen < HOLD


class DetectionCoordinator(DataUpdateCoordinator[dict[str, CameraEvent | None]]):
    """One cloud request per camera on each poll."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, cloud: XiaomiCloud,
        devices: list[CameraDevice],
    ) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} detection",
            update_interval=POLL_INTERVAL,
        )
        self.cloud = cloud
        self.devices = devices

    async def _async_update_data(self) -> dict[str, CameraEvent | None]:
        now = dt_util.utcnow()
        previous = self.data or {}
        latest: dict[str, CameraEvent | None] = {}
        failures = 0
        for device in self.devices:
            old = previous.get(device.did)
            try:
                events = await self.cloud.camera_events(
                    device,
                    int((now - LOOKBACK).timestamp() * 1000),
                    int(now.timestamp() * 1000) + 999,
                )
            except XiaomiError as err:
                failures += 1
                _LOGGER.warning("Cannot read alerts for %s: %s", device.name, err)
                latest[device.did] = old
                continue
            event = parse_event(events[0], now) if events else None
            if event is None:
                latest[device.did] = old
            elif old is not None and old.time == event.time:
                latest[device.did] = old  # same alert, keep when it was first seen
            elif self.data is None:
                # First poll after start-up: an alert that is already old must
                # not switch the sensors on.
                latest[device.did] = CameraEvent(event.time, event.types, event.time)
            else:
                latest[device.did] = event
        if self.devices and failures == len(self.devices):
            raise UpdateFailed("Cannot read camera alerts from the Xiaomi cloud")
        return latest
