"""Config flow for the Kulutusvaikutus integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_BASE_FEE,
    CONF_CHEAP_PERIOD_HOURS,
    CONF_ELECTRICITY_TAX,
    CONF_ENERGY_SENSOR,
    CONF_FIXED_PRICE,
    CONF_FLOOR_ZERO,
    CONF_INCLUDE_VAT,
    CONF_PROVIDER,
    CONF_RESOLUTION,
    CONF_TRANSFER_PRICE,
    CONF_VAT_PERCENT,
    DEFAULT_BASE_FEE,
    DEFAULT_CHEAP_PERIOD_HOURS,
    DEFAULT_ELECTRICITY_TAX,
    DEFAULT_FIXED_PRICE,
    DEFAULT_TRANSFER_PRICE,
    DEFAULT_VAT_PERCENT,
    DOMAIN,
    PROVIDER_CUSTOM,
    PROVIDER_OOMI,
    PROVIDER_TITLES,
    PROVIDERS,
    RESOLUTION_HOUR,
    RESOLUTION_QUARTER,
    UNIT_CENTS_PER_KWH,
)


def _provider_selector() -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=PROVIDERS,
            translation_key=CONF_PROVIDER,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _energy_sensor_selector() -> selector.EntitySelector:
    return selector.EntitySelector(
        selector.EntitySelectorConfig(
            domain="sensor", device_class=SensorDeviceClass.ENERGY
        )
    )


def _number(
    maximum: float, step: float, unit: str
) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0,
            max=maximum,
            step=step,
            unit_of_measurement=unit,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _contract_schema(provider: str, defaults: dict[str, Any]) -> vol.Schema:
    """Schema of the contract details, with formula fields for custom."""

    def required(key: str, default: Any) -> vol.Required:
        return vol.Required(key, default=defaults.get(key, default))

    fields: dict[Any, Any] = {
        required(CONF_FIXED_PRICE, DEFAULT_FIXED_PRICE): _number(
            100, 0.001, UNIT_CENTS_PER_KWH
        ),
        required(CONF_BASE_FEE, DEFAULT_BASE_FEE): _number(1000, 0.01, "€"),
        required(CONF_TRANSFER_PRICE, DEFAULT_TRANSFER_PRICE): _number(
            100, 0.001, UNIT_CENTS_PER_KWH
        ),
        required(CONF_ELECTRICITY_TAX, DEFAULT_ELECTRICITY_TAX): _number(
            100, 0.001, UNIT_CENTS_PER_KWH
        ),
        required(CONF_VAT_PERCENT, DEFAULT_VAT_PERCENT): _number(100, 0.1, "%"),
        required(CONF_CHEAP_PERIOD_HOURS, DEFAULT_CHEAP_PERIOD_HOURS): _number(
            24, 0.25, "h"
        ),
    }
    if provider == PROVIDER_CUSTOM:
        fields.update(
            {
                vol.Required(
                    CONF_RESOLUTION,
                    default=str(defaults.get(CONF_RESOLUTION, RESOLUTION_QUARTER)),
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[str(RESOLUTION_QUARTER), str(RESOLUTION_HOUR)],
                        translation_key=CONF_RESOLUTION,
                    )
                ),
                required(CONF_INCLUDE_VAT, True): selector.BooleanSelector(),
                required(CONF_FLOOR_ZERO, False): selector.BooleanSelector(),
            }
        )
    return vol.Schema(fields)


def _normalize(user_input: dict[str, Any]) -> dict[str, Any]:
    """Convert selector values to the types the coordinator expects."""
    data = dict(user_input)
    if CONF_RESOLUTION in data:
        data[CONF_RESOLUTION] = int(data[CONF_RESOLUTION])
    return data


class KulutusvaikutusConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._data: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return KulutusvaikutusOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the supplier and the consumption sensor."""
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_ENERGY_SENSOR])
            self._abort_if_unique_id_configured()
            self._data = dict(user_input)
            return await self.async_step_contract()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_PROVIDER, default=PROVIDER_OOMI
                    ): _provider_selector(),
                    vol.Required(CONF_ENERGY_SENSOR): _energy_sensor_selector(),
                }
            ),
        )

    async def async_step_contract(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the prices and, for a custom contract, the formula."""
        if user_input is not None:
            self._data.update(_normalize(user_input))
            return self.async_create_entry(
                title=PROVIDER_TITLES[self._data[CONF_PROVIDER]], data=self._data
            )

        return self.async_show_form(
            step_id="contract",
            data_schema=_contract_schema(self._data[CONF_PROVIDER], {}),
        )


class KulutusvaikutusOptionsFlow(OptionsFlow):
    """Change the contract after setup."""

    def __init__(self) -> None:
        """Initialize the flow."""
        self._options: dict[str, Any] = {}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the supplier and the consumption sensor."""
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            self._options = dict(user_input)
            return await self.async_step_contract()

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_PROVIDER, default=current[CONF_PROVIDER]
                    ): _provider_selector(),
                    vol.Required(
                        CONF_ENERGY_SENSOR, default=current[CONF_ENERGY_SENSOR]
                    ): _energy_sensor_selector(),
                }
            ),
        )

    async def async_step_contract(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the prices and, for a custom contract, the formula."""
        if user_input is not None:
            self._options.update(_normalize(user_input))
            # Follow the contract in the name unless the user has renamed it.
            title = PROVIDER_TITLES[self._options[CONF_PROVIDER]]
            entry = self.config_entry
            if entry.title in PROVIDER_TITLES.values() and entry.title != title:
                self.hass.config_entries.async_update_entry(entry, title=title)
            return self.async_create_entry(data=self._options)

        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="contract",
            data_schema=_contract_schema(self._options[CONF_PROVIDER], current),
        )
