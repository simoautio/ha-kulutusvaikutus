"""Constants for the Kulutusvaikutus integration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

DOMAIN: Final = "kulutusvaikutus"

CONF_PROVIDER: Final = "provider"
CONF_ENERGY_SENSOR: Final = "energy_sensor"
CONF_FIXED_PRICE: Final = "fixed_price"
CONF_BASE_FEE: Final = "base_fee"
CONF_VAT_PERCENT: Final = "vat_percent"
CONF_RESOLUTION: Final = "resolution"
CONF_INCLUDE_VAT: Final = "include_vat"
CONF_FLOOR_ZERO: Final = "floor_zero"
CONF_TRANSFER_PRICE: Final = "transfer_price"
CONF_ELECTRICITY_TAX: Final = "electricity_tax"
CONF_CHEAP_PERIOD_HOURS: Final = "cheap_period_hours"

PROVIDER_OOMI: Final = "oomi_jousto"
PROVIDER_LUMME: Final = "lumme_joustosahko"
PROVIDER_HELEN: Final = "helen_valkkysahko"
PROVIDER_FORTUM: Final = "fortum_duo"
PROVIDER_VAASAN_SAHKO: Final = "vaasan_sahko_vaikuttaja"
PROVIDER_CUSTOM: Final = "custom"

RESOLUTION_QUARTER: Final = 15
RESOLUTION_HOUR: Final = 60

DEFAULT_VAT_PERCENT: Final = 25.5
DEFAULT_FIXED_PRICE: Final = 9.0
DEFAULT_BASE_FEE: Final = 0.0
DEFAULT_TRANSFER_PRICE: Final = 0.0
# Electricity tax class I from 1.4.2026: 2.325 c/kWh + VAT 25.5 %.
DEFAULT_ELECTRICITY_TAX: Final = 2.918
DEFAULT_CHEAP_PERIOD_HOURS: Final = 3.0

# The Finnish price area follows Finnish time, so calendar months are
# always evaluated in this time zone regardless of the HA time zone.
MARKET_TIME_ZONE: Final = "Europe/Helsinki"

UNIT_CENTS_PER_KWH: Final = "c/kWh"
# The unit the Energy dashboard expects for an electricity price entity.
UNIT_EUR_PER_KWH: Final = "EUR/kWh"

STORAGE_VERSION: Final = 1


@dataclass(frozen=True, slots=True)
class Formula:
    """How a contract turns consumption and spot prices into the impact."""

    # Length of one calculation period in minutes (15 or 60).
    resolution: int
    # Whether VAT is added on top of the impact calculated from spot prices.
    include_vat: bool
    # Whether fixed energy price + impact is floored at zero.
    floor_zero: bool


# Formulas verified against the suppliers' published product terms.
#
# Oomi Jousto (terms valid from 1.4.2026):
#   impact = A / B - C, calculated per quarter hour for the billing period
#   A = sum(quarter consumption * quarter spot price)
#   B = total consumption, C = average spot price of the period
#
# Lumme Energia Joustosähkö (consumer terms valid from 1.1.2026):
#   the same A / B - C per quarter hour as Oomi Jousto.
#
# Helen Välkkysähkö (fixed-term consumer terms; formerly Väre Välkky-sähkö):
#   impact = (A - B) / E per calendar month, using the spot price of the
#   meter's measurement period; the invoiced energy price cannot be negative.
#
# Fortum Duo (product page): hourly consumption * hourly spot price, divided
#   by the month's consumption, minus the month's average spot price.
#
# Vaasan Sähkö Vaikuttaja:
#   impact = MA / E - K, calculated per hour for the calendar month, VAT is
#   added, and energy fee + impact cannot be negative.
PROVIDER_FORMULAS: Final[dict[str, Formula]] = {
    PROVIDER_OOMI: Formula(
        resolution=RESOLUTION_QUARTER, include_vat=True, floor_zero=False
    ),
    PROVIDER_LUMME: Formula(
        resolution=RESOLUTION_QUARTER, include_vat=True, floor_zero=False
    ),
    PROVIDER_HELEN: Formula(
        resolution=RESOLUTION_QUARTER, include_vat=True, floor_zero=True
    ),
    PROVIDER_FORTUM: Formula(
        resolution=RESOLUTION_HOUR, include_vat=True, floor_zero=False
    ),
    PROVIDER_VAASAN_SAHKO: Formula(
        resolution=RESOLUTION_HOUR, include_vat=True, floor_zero=True
    ),
}

# Config entry titles, which also become the device names.
PROVIDER_TITLES: Final[dict[str, str]] = {
    PROVIDER_OOMI: "Oomi Jousto",
    PROVIDER_LUMME: "Lumme Joustosähkö",
    PROVIDER_HELEN: "Helen Välkkysähkö",
    PROVIDER_FORTUM: "Fortum Duo",
    PROVIDER_VAASAN_SAHKO: "Vaasan Sähkö Vaikuttaja",
    PROVIDER_CUSTOM: "Kulutusvaikutus",
}

PROVIDERS: Final = [
    PROVIDER_OOMI,
    PROVIDER_LUMME,
    PROVIDER_HELEN,
    PROVIDER_FORTUM,
    PROVIDER_VAASAN_SAHKO,
    PROVIDER_CUSTOM,
]
