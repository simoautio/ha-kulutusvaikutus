"""Tests for the setup and options forms."""

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.kulutusvaikutus.const import (
    CONF_BASE_FEE,
    CONF_ENERGY_SENSOR,
    CONF_FIXED_PRICE,
    CONF_FLOOR_ZERO,
    CONF_INCLUDE_VAT,
    CONF_PROVIDER,
    CONF_RESOLUTION,
    CONF_TRANSFER_PRICE,
    DOMAIN,
)

pytestmark = pytest.mark.usefixtures("integration")

SENSOR = "sensor.energy"


async def _start(hass, provider):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PROVIDER: provider, CONF_ENERGY_SENSOR: SENSOR}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "contract"
    return result


async def _unload_all(hass):
    for entry in hass.config_entries.async_entries(DOMAIN):
        await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_oomi_setup(hass):
    result = await _start(hass, "oomi_jousto")
    # The formula of a known contract is not asked.
    assert CONF_RESOLUTION not in result["data_schema"].schema

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_FIXED_PRICE: 9.09, CONF_BASE_FEE: 5.9}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Oomi Jousto"
    assert result["data"][CONF_PROVIDER] == "oomi_jousto"
    assert result["data"][CONF_ENERGY_SENSOR] == SENSOR
    assert result["data"][CONF_FIXED_PRICE] == 9.09
    assert result["data"][CONF_BASE_FEE] == 5.9
    assert result["data"][CONF_TRANSFER_PRICE] == 0
    await _unload_all(hass)


async def test_custom_contract_asks_for_the_formula(hass):
    result = await _start(hass, "custom")
    assert CONF_RESOLUTION in result["data_schema"].schema

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_FIXED_PRICE: 7.5,
            CONF_RESOLUTION: "60",
            CONF_INCLUDE_VAT: False,
            CONF_FLOOR_ZERO: True,
        },
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_RESOLUTION] == 60
    assert result["data"][CONF_INCLUDE_VAT] is False
    assert result["data"][CONF_FLOOR_ZERO] is True
    await _unload_all(hass)


async def test_same_sensor_cannot_be_added_twice(hass):
    MockConfigEntry(domain=DOMAIN, unique_id=SENSOR).add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_PROVIDER: "oomi_jousto", CONF_ENERGY_SENSOR: SENSOR},
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_change_contract_and_title(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Oomi Jousto",
        unique_id=SENSOR,
        data={
            CONF_PROVIDER: "oomi_jousto",
            CONF_ENERGY_SENSOR: SENSOR,
            CONF_FIXED_PRICE: 9.0,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "init"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_PROVIDER: "vaasan_sahko_vaikuttaja", CONF_ENERGY_SENSOR: SENSOR},
    )
    assert result["step_id"] == "contract"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_FIXED_PRICE: 8.0}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_PROVIDER] == "vaasan_sahko_vaikuttaja"
    assert entry.options[CONF_FIXED_PRICE] == 8.0
    assert entry.title == "Vaasan Sähkö Vaikuttaja"
    await _unload_all(hass)
