"""Shared base for the alert entities."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, TARGET_MODELS
from .detection import CameraEvent, DetectionCoordinator


class DetectionEntity(CoordinatorEntity[DetectionCoordinator]):
    _attr_has_entity_name = True

    def __init__(
        self, coordinator: DetectionCoordinator,
        description: EntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        device = coordinator.device
        self._attr_unique_id = f"{device.did}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device.did)},
            name=device.name,
            manufacturer="Xiaomi",
            model=TARGET_MODELS.get(device.model, device.model),
        )

    @property
    def available(self) -> bool:
        return self.coordinator.ready

    @property
    def event(self) -> CameraEvent | None:
        return self.coordinator.data
