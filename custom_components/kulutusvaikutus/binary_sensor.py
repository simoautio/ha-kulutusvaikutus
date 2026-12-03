"""Binary sensors for the Kulutusvaikutus integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import KulutusvaikutusConfigEntry, Snapshot
from .entity import KulutusvaikutusEntity


@dataclass(frozen=True, kw_only=True)
class KulutusvaikutusBinarySensorDescription(BinarySensorEntityDescription):
    """Describes a Kulutusvaikutus binary sensor."""

    value_fn: Callable[[Snapshot], bool | None]


BINARY_SENSORS: tuple[KulutusvaikutusBinarySensorDescription, ...] = (
    KulutusvaikutusBinarySensorDescription(
        key="cheaper_than_average",
        translation_key="cheaper_than_average",
        value_fn=lambda data: data.cheaper_than_average,
    ),
    KulutusvaikutusBinarySensorDescription(
        key="cheapest_period_active",
        translation_key="cheapest_period_active",
        value_fn=lambda data: data.cheapest_active,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KulutusvaikutusConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the binary sensors of a config entry."""
    async_add_entities(
        KulutusvaikutusBinarySensor(entry.runtime_data, entry, description)
        for description in BINARY_SENSORS
    )


class KulutusvaikutusBinarySensor(KulutusvaikutusEntity, BinarySensorEntity):
    """An on/off value calculated by the coordinator."""

    entity_description: KulutusvaikutusBinarySensorDescription

    @property
    def is_on(self) -> bool | None:
        """Return the calculated state."""
        return self.entity_description.value_fn(self.coordinator.data)
