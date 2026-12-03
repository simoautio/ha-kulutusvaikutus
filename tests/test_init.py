"""Tests that run the whole integration inside Home Assistant."""

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.helpers import entity_registry as er

from custom_components.kulutusvaikutus.const import (
    CONF_BASE_FEE,
    CONF_ELECTRICITY_TAX,
    CONF_ENERGY_SENSOR,
    CONF_FIXED_PRICE,
    CONF_PROVIDER,
    CONF_TRANSFER_PRICE,
    CONF_VAT_PERCENT,
    DOMAIN,
)
from custom_components.kulutusvaikutus.diagnostics import (
    async_get_config_entry_diagnostics,
)

pytestmark = pytest.mark.usefixtures("integration")

SENSOR = "sensor.energy"
ATTRIBUTES = {"unit_of_measurement": "kWh", "device_class": "energy"}
VAT = 1.255
FIXED_PRICE = 9.0
BASE_FEE = 5.0
TRANSFER = 4.0
TAX = 3.0
STORAGE_KEY = f"{DOMAIN}.test"

# November 2026 starts at 31.10. 22:00 UTC. Until 10.11. 12:00 UTC there are
# 230 full hours of prices 2, 2, 6, 6 and then the quarters 2, 2, 6.
AVERAGE = (230 * 16 + 10) / (230 * 4 + 3)


def _entry(**data):
    return MockConfigEntry(
        domain=DOMAIN,
        entry_id="test",
        title="Oomi Jousto",
        unique_id=SENSOR,
        data={
            CONF_PROVIDER: "oomi_jousto",
            CONF_ENERGY_SENSOR: SENSOR,
            CONF_FIXED_PRICE: FIXED_PRICE,
            CONF_BASE_FEE: BASE_FEE,
            CONF_TRANSFER_PRICE: TRANSFER,
            CONF_ELECTRICITY_TAX: TAX,
            CONF_VAT_PERCENT: 25.5,
            **data,
        },
    )


async def _setup(hass, entry):
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _read(hass, freezer, moment, value):
    freezer.move_to(moment)
    hass.states.async_set(SENSOR, str(value), ATTRIBUTES)
    await hass.async_block_till_done()


def _state(hass, platform, key):
    entity_id = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"test_{key}"
    )
    assert entity_id is not None, key
    return hass.states.get(entity_id)


def _value(hass, key):
    return float(_state(hass, "sensor", key).state)


async def _consume(hass, freezer):
    """Use 4 kWh: 3 kWh in cheap quarters and 1 kWh in an expensive one."""
    await _read(hass, freezer, "2026-11-10 12:00:05+00:00", 100)
    entry = _entry()
    await _setup(hass, entry)
    # 1 kWh inside the 12:00 quarter.
    await _read(hass, freezer, "2026-11-10 12:10:00+00:00", 101)
    # 3 kWh over 30 minutes: 0.5 to 12:00, 1.5 to 12:15 and 1.0 to 12:30.
    await _read(hass, freezer, "2026-11-10 12:40:00+00:00", 104)
    return entry


async def test_impact_follows_consumption(hass, freezer):
    entry = await _consume(hass, freezer)

    weighted = (3 * 2.0 + 1 * 6.0) / 4
    impact = (weighted - AVERAGE) * VAT
    difference = (6.0 - AVERAGE) * VAT
    assert _value(hass, "consumption") == pytest.approx(4.0, abs=0.06)
    assert _value(hass, "impact") == pytest.approx(impact, abs=0.006)
    assert _value(hass, "weighted_average_price") == pytest.approx(
        weighted * VAT, abs=0.006
    )
    assert _value(hass, "average_spot_price") == pytest.approx(
        AVERAGE * VAT, abs=0.006
    )
    assert _value(hass, "effective_price") == pytest.approx(
        FIXED_PRICE + impact, abs=0.006
    )
    assert _value(hass, "impact_cost") == pytest.approx(impact * 4 / 100, abs=0.006)
    assert _value(hass, "total_cost") == pytest.approx(
        (FIXED_PRICE + impact) * 4 / 100 + BASE_FEE, abs=0.006
    )

    # Right now the price is the expensive one.
    assert _value(hass, "spot_price_quarter") == pytest.approx(6.0 * VAT, abs=0.001)
    assert _value(hass, "current_price_difference") == pytest.approx(
        difference, abs=0.006
    )
    assert _value(hass, "total_price") == pytest.approx(
        FIXED_PRICE + impact + TRANSFER + TAX, abs=0.006
    )
    assert _value(hass, "energy_dashboard_price") == pytest.approx(
        (FIXED_PRICE + difference + TRANSFER + TAX) / 100, abs=0.0001
    )
    # 48 of today's 96 quarters are cheaper.
    assert _value(hass, "price_rank") == 49
    assert _state(hass, "binary_sensor", "cheaper_than_average").state == "off"

    prices = _state(hass, "sensor", "spot_price_quarter").attributes["prices"]
    assert len(prices) == 2 * 96
    assert prices[0]["start"] == "2026-11-10T00:00:00+02:00"
    assert prices[0]["value"] == pytest.approx(2.0 * VAT, abs=0.001)

    # Every 3 hour run costs the same, so the first one of the day wins.
    cheapest = _state(hass, "sensor", "cheapest_period_start")
    assert cheapest.state == "2026-11-09T22:00:00+00:00"
    assert _state(hass, "binary_sensor", "cheapest_period_active").state == "off"

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_cheap_quarter_turns_binary_sensor_on(hass, freezer):
    entry = await _consume(hass, freezer)
    await _read(hass, freezer, "2026-11-10 13:05:00+00:00", 104.5)

    assert _state(hass, "binary_sensor", "cheaper_than_average").state == "on"
    assert _value(hass, "price_rank") == 1

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_month_change_finalizes_previous_month(hass, freezer):
    entry = await _consume(hass, freezer)
    # 00:20 on 1.12. Finnish time; 6 kWh used since the last reading.
    await _read(hass, freezer, "2026-11-30 22:20:00+00:00", 110)

    previous = _state(hass, "sensor", "previous_impact")
    assert previous.attributes["month"] == "2026-11"
    assert float(previous.state) < 0
    # Only the last 20 minutes of the gap belong to December.
    december = 6 * 20 / (20 * 24 * 60 + 9 * 60 + 40)
    assert previous.attributes["consumption_kwh"] == pytest.approx(
        10 - december, abs=0.001
    )
    assert _state(hass, "sensor", "impact").attributes["month"] == "2026-12"
    assert _state(
        hass, "sensor", "impact"
    ).attributes["consumption_kwh"] == pytest.approx(december, abs=0.001)

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_unload_saves_consumption(hass, freezer, hass_storage):
    entry = await _consume(hass, freezer)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    stored = hass_storage[STORAGE_KEY]["data"]
    assert stored["energy_sensor"] == SENSOR
    assert stored["last_value"] == 104
    assert sum(stored["consumption"].values()) == pytest.approx(4.0)


@pytest.mark.parametrize(
    ("stored_sensor", "expected"), [(SENSOR, 40.0), ("sensor.other", 0.0)]
)
async def test_baseline_is_kept_only_for_the_same_sensor(
    hass, freezer, hass_storage, stored_sensor, expected
):
    await _read(hass, freezer, "2026-11-10 12:00:00+00:00", 100)
    hass_storage[STORAGE_KEY] = {
        "version": 1,
        "minor_version": 1,
        "key": STORAGE_KEY,
        "data": {
            "energy_sensor": stored_sensor,
            "month": "2026-11",
            "consumption": {},
            "previous": {},
            "backfilled": True,
            "last_value": 60.0,
            "last_ts": 1794308400.0,  # 2026-11-10 11:00 UTC
        },
    }
    entry = _entry()
    await _setup(hass, entry)

    assert _value(hass, "consumption") == pytest.approx(expected, abs=0.06)

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_diagnostics(hass, freezer):
    entry = await _consume(hass, freezer)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["config"][CONF_PROVIDER] == "oomi_jousto"
    assert diagnostics["state"]["month"] == "2026-11"
    assert diagnostics["state"]["consumption_kwh"] == pytest.approx(4.0)
    assert diagnostics["state"]["price_slots"] > 0

    assert await hass.config_entries.async_unload(entry.entry_id)
