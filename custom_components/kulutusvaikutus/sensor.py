"""Sensors for the Kulutusvaikutus integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import CURRENCY_EURO, EntityCategory, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, UNIT_CENTS_PER_KWH
from .coordinator import (
    KulutusvaikutusConfigEntry,
    KulutusvaikutusCoordinator,
    Snapshot,
)


@dataclass(frozen=True, kw_only=True)
class KulutusvaikutusSensorDescription(SensorEntityDescription):
    """Describes a Kulutusvaikutus sensor."""

    value_fn: Callable[[Snapshot], Any]
    attributes_fn: Callable[[Snapshot], dict[str, Any]] | None = None


def _price(key: str, value_fn: Callable[[Snapshot], Any], **kwargs: Any):
    return KulutusvaikutusSensorDescription(
        key=key,
        translation_key=key,
        native_unit_of_measurement=UNIT_CENTS_PER_KWH,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=value_fn,
        **{"suggested_display_precision": 2, **kwargs},
    )


def _money(key: str, value_fn: Callable[[Snapshot], Any], **kwargs: Any):
    return KulutusvaikutusSensorDescription(
        key=key,
        translation_key=key,
        native_unit_of_measurement=CURRENCY_EURO,
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=2,
        value_fn=value_fn,
        **kwargs,
    )


SENSORS: tuple[KulutusvaikutusSensorDescription, ...] = (
    _price(
        "impact",
        lambda data: data.impact,
        attributes_fn=lambda data: {
            "month": data.month,
            "weighted_average_price": data.weighted_average,
            "average_spot_price": data.average_price,
            "consumption_kwh": data.consumption,
        },
    ),
    _price("effective_price", lambda data: data.effective_price),
    _price("weighted_average_price", lambda data: data.weighted_average),
    _price("average_spot_price", lambda data: data.average_price),
    _price("current_spot_price", lambda data: data.current_price),
    _price(
        "spot_price_quarter",
        lambda data: data.quarter_price,
        suggested_display_precision=3,
        attributes_fn=lambda data: {
            "today_average": data.today_average,
            "today_min": data.today_min,
            "today_max": data.today_max,
            "tomorrow_available": data.tomorrow_available,
            "prices": data.price_series,
        },
    ),
    _price(
        "current_price_difference", lambda data: data.current_price_difference
    ),
    KulutusvaikutusSensorDescription(
        key="consumption",
        translation_key="consumption",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=1,
        value_fn=lambda data: data.consumption,
    ),
    _money("impact_cost", lambda data: data.impact_cost),
    _money("energy_cost", lambda data: data.energy_cost),
    _money("total_cost", lambda data: data.total_cost),
    _price(
        "previous_impact",
        lambda data: data.previous_impact,
        attributes_fn=lambda data: {
            "month": data.previous_month,
            "consumption_kwh": data.previous_consumption,
            "impact_cost": data.previous_impact_cost,
        },
    ),
    KulutusvaikutusSensorDescription(
        key="prices_updated",
        translation_key="prices_updated",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.prices_updated,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KulutusvaikutusConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensors of a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        KulutusvaikutusSensor(coordinator, entry, description)
        for description in SENSORS
    )


class KulutusvaikutusSensor(
    CoordinatorEntity[KulutusvaikutusCoordinator], SensorEntity
):
    """A value calculated by the Kulutusvaikutus coordinator."""

    entity_description: KulutusvaikutusSensorDescription
    _attr_has_entity_name = True
    # The price list is large and already kept as history by the state itself.
    _unrecorded_attributes = frozenset({"prices"})

    def __init__(
        self,
        coordinator: KulutusvaikutusCoordinator,
        entry: KulutusvaikutusConfigEntry,
        description: KulutusvaikutusSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
            manufacturer="Kulutusvaikutus",
        )

    @property
    def native_value(self) -> Any:
        """Return the calculated value."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the details behind the value."""
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.coordinator.data)
