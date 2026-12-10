"""Per-camera polling and independent motion and person pulses."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .protocol.cloud import CameraDevice, XiaomiCloud
from .protocol.errors import XiaomiError

_LOGGER = logging.getLogger(__name__)

HOLD = timedelta(seconds=90)
LOOKBACK = timedelta(days=1)
MAX_BACKOFF = timedelta(minutes=15)
# Xiaomi combines classifications with colons. Match whole tags so unrelated
# names containing "face" or "people" cannot fire an automation.
PERSON_TAGS = frozenset({
    "people", "peoplemotion", "face", "facemotion", "facedetection",
    "facerecognition", "knownface", "unknownface", "familiarface", "strangerface",
    "person", "personmotion", "humanmotion",
})
MOTION_TAGS = PERSON_TAGS | {
    "motion", "objectmotion", "motiondetection", "petmotion", "animalmotion",
    "vehiclemotion", "carmotion",
}


@dataclass(frozen=True)
class CameraEvent:
    time: datetime
    types: tuple[str, ...]

    @property
    def person(self) -> bool:
        return any(kind.casefold() in PERSON_TAGS for kind in self.types)

    @property
    def motion(self) -> bool:
        return any(kind.casefold() in MOTION_TAGS for kind in self.types)

    def merged(self, other: CameraEvent) -> CameraEvent:
        """Mi Home may enrich an existing alert with additional classifications."""
        return CameraEvent(self.time, tuple(dict.fromkeys(self.types + other.types)))


def parse_event(raw: dict) -> CameraEvent | None:
    try:
        created = datetime.fromtimestamp(int(raw["createTime"]) / 1000, UTC)
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return None
    kind = raw.get("eventType")
    if not isinstance(kind, str):
        return None
    types = tuple(dict.fromkeys(t.strip() for t in kind.split(":") if t.strip()))
    return CameraEvent(created, types) if types else None


class DetectionCoordinator(DataUpdateCoordinator[CameraEvent | None]):
    """A slow or unavailable camera only affects its own alert entities."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        cloud: XiaomiCloud,
        device: CameraDevice,
        interval_seconds: int,
        save_credentials: Callable[[], None],
    ) -> None:
        self._interval = timedelta(seconds=interval_seconds)
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} alerts ({device.name})",
            update_interval=self._interval,
        )
        self.device = device
        self._cloud = cloud
        self._save_credentials = save_credentials
        self._cutoff: datetime | None = None
        self._recent: dict[datetime, CameraEvent] = {}
        self._timers: dict[str, asyncio.TimerHandle] = {}
        self._closed = False

    @property
    def ready(self) -> bool:
        """Keep the entities unavailable until the first successful background read."""
        return not self._closed and self._cutoff is not None and self.last_update_success

    def is_active(self, key: str) -> bool:
        return key in self._timers

    def _pulse(self, key: str) -> None:
        if timer := self._timers.pop(key, None):
            timer.cancel()
        self._timers[key] = self.hass.loop.call_later(
            HOLD.total_seconds(), self._expire, key
        )

    def _expire(self, key: str) -> None:
        self._timers.pop(key, None)
        self.async_update_listeners()

    def _clear_pulses(self) -> None:
        for timer in self._timers.values():
            timer.cancel()
        self._timers.clear()

    async def async_shutdown(self) -> None:
        """Home Assistant registers this callback when the coordinator is created."""
        self._closed = True
        self._clear_pulses()
        await super().async_shutdown()

    async def _async_update_data(self) -> CameraEvent | None:
        start = dt_util.utcnow()
        try:
            try:
                rows = await self._cloud.camera_events(
                    self.device,
                    int((start - LOOKBACK).timestamp() * 1000),
                    int(start.timestamp() * 1000),
                )
            finally:
                # An authentication retry can rotate the token even if it then fails.
                if not self._closed:
                    self._save_credentials()
            if self._closed:
                return self.data
            events = [
                event for row in rows
                if (event := parse_event(row)) and start - LOOKBACK <= event.time <= start
            ]
            if rows and not events:
                raise UpdateFailed("No valid camera alerts in the requested time range")
        except (XiaomiError, TimeoutError, UpdateFailed) as err:
            self._clear_pulses()
            interval = self.update_interval or self._interval
            self.update_interval = max(self._interval, min(interval * 2, MAX_BACKOFF))
            raise UpdateFailed(f"Cannot read camera alerts ({err})") from None

        self.update_interval = self._interval
        return self._apply(events, start, dt_util.utcnow())

    def _apply(
        self, events: list[CameraEvent], start: datetime, received: datetime
    ) -> CameraEvent | None:
        # Never reopen a discarded history window after a backwards clock jump.
        cutoff = max(self._cutoff or start, received - max(HOLD, 2 * self._interval))
        self._cutoff = cutoff
        self._recent = {t: e for t, e in self._recent.items() if t > cutoff}

        latest = self.data
        ordered = sorted(events, key=lambda e: e.time)
        # A current batch can include a late upload behind the newest row.
        # An entirely older response cannot safely introduce unseen alerts.
        current = latest is None or bool(ordered and ordered[-1].time >= latest.time)
        for event in ordered:
            known = self._recent.get(event.time)
            newer = latest is None or event.time > latest.time
            if newer:
                latest = event
            elif event.time == latest.time:
                latest = latest.merged(event)
            # Never replay old history or move Last alert backwards. An alert
            # already processed in this session may still acquire a person tag.
            if event.time <= cutoff or (not current and known is None):
                continue
            if event.motion and (known is None or not known.motion):
                self._pulse("motion")
            if event.person and (known is None or not known.person):
                self._pulse("person")
            self._recent[event.time] = known.merged(event) if known else event
        return latest
