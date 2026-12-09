"""Motion and person sensors from Mi Home camera alerts."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .detection import is_active
from .entity import DetectionEntity

SENSORS = (
    BinarySensorEntityDescription(
        key="motion", translation_key="motion", device_class=BinarySensorDeviceClass.MOTION
    ),
    BinarySensorEntityDescription(
        key="person", translation_key="person", device_class=BinarySensorDeviceClass.OCCUPANCY
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.detection
    async_add_entities(
        DetectionBinarySensor(coordinator, device, description)
        for device in coordinator.devices
        for description in SENSORS
    )


class DetectionBinarySensor(DetectionEntity, BinarySensorEntity):
    """On for a short while after a new alert of the matching kind."""

    @property
    def is_on(self) -> bool:
        return is_active(
            self.event, dt_util.utcnow(), person=self.entity_description.key == "person"
        )
