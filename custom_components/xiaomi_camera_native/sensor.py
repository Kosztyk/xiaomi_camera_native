"""Time and kind of the latest Mi Home camera alert."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import DetectionEntity

LAST_ALERT = SensorEntityDescription(
    key="last_alert", translation_key="last_alert", device_class=SensorDeviceClass.TIMESTAMP
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.detection
    async_add_entities(
        LastAlertSensor(coordinator, device, LAST_ALERT) for device in coordinator.devices
    )


class LastAlertSensor(DetectionEntity, SensorEntity):
    @property
    def native_value(self) -> datetime | None:
        return self.event.time if self.event else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.event:
            return None
        return {"event_type": ":".join(self.event.types), "person": self.event.person}
