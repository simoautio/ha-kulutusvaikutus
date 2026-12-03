"""Base entity for the Kulutusvaikutus integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import KulutusvaikutusConfigEntry, KulutusvaikutusCoordinator


class KulutusvaikutusEntity(CoordinatorEntity[KulutusvaikutusCoordinator]):
    """An entity whose value is calculated by the coordinator."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: KulutusvaikutusCoordinator,
        entry: KulutusvaikutusConfigEntry,
        description: EntityDescription,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
            manufacturer="Kulutusvaikutus",
        )
