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
    async_add_entities(
        DetectionBinarySensor(coordinator, description)
        for coordinator in entry.runtime_data.detection
        for description in SENSORS
    )


class DetectionBinarySensor(DetectionEntity, BinarySensorEntity):
    """On for a short while after a new alert of the matching kind."""

    @property
    def is_on(self) -> bool:
        return self.coordinator.is_active(self.entity_description.key)
