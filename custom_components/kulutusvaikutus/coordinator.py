"""Coordinator that tracks consumption and spot prices for one contract."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfEnergy,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import EnergyConverter

from .api import PriceApiError, fetch_prices
from .calc import (
    SLOT_SECONDS,
    EnergyTracker,
    cheapest_period,
    compute_impact,
    month_bounds,
    month_key,
    price_rank,
    slot_start,
)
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
    MARKET_TIME_ZONE,
    PROVIDER_FORMULAS,
    RESOLUTION_QUARTER,
    STORAGE_VERSION,
    Formula,
)

_LOGGER = logging.getLogger(__name__)

SAVE_DELAY_SECONDS = 60
# Prices are refetched for the whole month this often to pick up corrections.
FULL_REFRESH_INTERVAL = timedelta(hours=6)
# Next day's prices are published around 14:00 Finnish time.
TOMORROW_PRICES_AVAILABLE_HOUR = 14

type KulutusvaikutusConfigEntry = ConfigEntry[KulutusvaikutusCoordinator]


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Values exposed by the sensors. Prices include VAT when configured."""

    month: str
    impact: float | None = None
    weighted_average: float | None = None
    average_price: float | None = None
    consumption: float = 0.0
    effective_price: float | None = None
    impact_cost: float | None = None
    energy_cost: float | None = None
    total_cost: float | None = None
    current_price: float | None = None
    current_price_difference: float | None = None
    previous_month: str | None = None
    previous_impact: float | None = None
    previous_consumption: float | None = None
    previous_impact_cost: float | None = None
    prices_updated: datetime | None = None
    # Quarter-hour spot price including VAT, and the series for charts.
    quarter_price: float | None = None
    price_series: list[dict[str, Any]] = field(default_factory=list)
    today_average: float | None = None
    today_min: float | None = None
    today_max: float | None = None
    tomorrow_available: bool = False
    # Fixed price + impact + transfer + electricity tax (c/kWh).
    total_price: float | None = None
    # Marginal price of electricity used right now (EUR/kWh).
    energy_dashboard_price: float | None = None
    cheaper_than_average: bool | None = None
    # 1 = the cheapest quarter hour of today.
    price_rank: int | None = None
    # The cheapest run of consecutive quarter hours of today and tomorrow.
    cheapest_start: datetime | None = None
    cheapest_end: datetime | None = None
    cheapest_average: float | None = None
    tomorrow_cheapest_start: datetime | None = None
    tomorrow_cheapest_end: datetime | None = None
    tomorrow_cheapest_average: float | None = None
    cheapest_active: bool | None = None


class KulutusvaikutusCoordinator(DataUpdateCoordinator[Snapshot]):
    """Collect consumption per quarter hour and calculate the impact."""

    config_entry: KulutusvaikutusConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: KulutusvaikutusConfigEntry
    ) -> None:
        """Initialize the coordinator from a config entry."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=None,
        )
        config = {**entry.data, **entry.options}
        self.energy_sensor: str = config[CONF_ENERGY_SENSOR]
        self.provider: str = config[CONF_PROVIDER]
        self.formula: Formula = PROVIDER_FORMULAS.get(self.provider) or Formula(
            resolution=int(config.get(CONF_RESOLUTION, RESOLUTION_QUARTER)),
            include_vat=config.get(CONF_INCLUDE_VAT, True),
            floor_zero=config.get(CONF_FLOOR_ZERO, False),
        )
        self.fixed_price: float = config.get(CONF_FIXED_PRICE, DEFAULT_FIXED_PRICE)
        self.base_fee: float = config.get(CONF_BASE_FEE, DEFAULT_BASE_FEE)
        self.transfer_price: float = config.get(
            CONF_TRANSFER_PRICE, DEFAULT_TRANSFER_PRICE
        )
        self.electricity_tax: float = config.get(
            CONF_ELECTRICITY_TAX, DEFAULT_ELECTRICITY_TAX
        )
        self._cheap_period_slots = max(
            1,
            round(
                config.get(CONF_CHEAP_PERIOD_HOURS, DEFAULT_CHEAP_PERIOD_HOURS) * 4
            ),
        )
        vat_percent = config.get(CONF_VAT_PERCENT, DEFAULT_VAT_PERCENT)
        self._vat_multiplier = 1 + vat_percent / 100
        self._price_multiplier = (
            self._vat_multiplier if self.formula.include_vat else 1.0
        )
        self._series_cache: tuple[Any, dict[str, Any]] | None = None

        self._tz = ZoneInfo(MARKET_TIME_ZONE)
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._month: str = month_key(dt_util.utcnow(), self._tz)
        self._consumption: dict[int, float] = {}
        self._previous: dict[str, Any] = {}
        self._tracker = EnergyTracker()
        self._backfilled = False
        self._save_scheduled = False

        # Spot prices in c/kWh without VAT, keyed by quarter-hour start.
        self._prices: dict[int, float] = {}
        self._prices_updated: datetime | None = None
        self._last_full_refresh: datetime | None = None
        self._unsubscribers: list[CALLBACK_TYPE] = []

    async def async_setup(self) -> None:
        """Load stored data, fetch prices and start listening."""
        await self._async_load()
        now = dt_util.utcnow()

        await self._async_refresh_prices(now, force_full=True)
        # The reading is handled before the month check so that consumption
        # from before a month change still counts towards the old month.
        if (state := self.hass.states.get(self.energy_sensor)) is not None:
            self._process_state(state, now)
        self._roll_month_if_needed(now)
        if not self._backfilled:
            await self._async_backfill_from_statistics(now)
            self._backfilled = True

        self._unsubscribers.append(
            async_track_state_change_event(
                self.hass, [self.energy_sensor], self._handle_state_change
            )
        )
        self._unsubscribers.append(
            async_track_time_change(
                self.hass, self._handle_tick, minute=[0, 15, 30, 45], second=10
            )
        )
        self._schedule_save()
        self.async_set_updated_data(self._snapshot(now))

    async def async_shutdown(self) -> None:
        """Stop listening and persist the collected consumption."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers.clear()
        await self._store.async_save(self._data_to_save())
        await super().async_shutdown()

    # Storage

    async def _async_load(self) -> None:
        stored = await self._store.async_load()
        if not stored:
            return
        self._month = stored.get("month", self._month)
        self._consumption = {
            int(ts): float(value)
            for ts, value in stored.get("consumption", {}).items()
        }
        self._previous = stored.get("previous", {})
        self._backfilled = stored.get("backfilled", False)
        # A baseline from another sensor would show up as bogus consumption.
        if stored.get("energy_sensor") == self.energy_sensor:
            self._tracker = EnergyTracker(
                stored.get("last_value"), stored.get("last_ts")
            )

    @callback
    def _data_to_save(self) -> dict[str, Any]:
        self._save_scheduled = False
        return {
            "energy_sensor": self.energy_sensor,
            "month": self._month,
            "consumption": {str(ts): value for ts, value in self._consumption.items()},
            "previous": self._previous,
            "backfilled": self._backfilled,
            "last_value": self._tracker.last_value,
            "last_ts": self._tracker.last_ts,
        }

    @callback
    def _schedule_save(self) -> None:
        # async_delay_save restarts its timer on every call, so a frequently
        # updating sensor would otherwise postpone the save forever.
        if self._save_scheduled:
            return
        self._save_scheduled = True
        self._store.async_delay_save(self._data_to_save, SAVE_DELAY_SECONDS)

    # Consumption

    @callback
    def _handle_state_change(self, event: Event[EventStateChangedData]) -> None:
        if (state := event.data["new_state"]) is None:
            return
        now = dt_util.utcnow()
        used = self._process_state(state, now)
        self._roll_month_if_needed(now)
        if used:
            self._schedule_save()
            self.async_set_updated_data(self._snapshot(now))

    @callback
    def _process_state(self, state: State, now: datetime) -> bool:
        """Add the consumption of a new meter reading. Return True if used."""
        if state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return False
        try:
            value = float(state.state)
        except ValueError:
            return False

        unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
        if unit in EnergyConverter.VALID_UNITS and unit != UnitOfEnergy.KILO_WATT_HOUR:
            value = EnergyConverter.convert(value, unit, UnitOfEnergy.KILO_WATT_HOUR)

        added = self._tracker.add_reading(value, now.timestamp())
        for slot, energy in added.items():
            self._consumption[slot] = self._consumption.get(slot, 0.0) + energy

        # Consumption from before the month change belongs to the old month.
        month_start, _ = month_bounds(now, self._tz)
        if self._month == month_key(now, self._tz) and any(
            slot < month_start for slot in added
        ):
            self._finalize_previous_month(month_start)
        return True

    async def _async_backfill_from_statistics(self, now: datetime) -> None:
        """Fill the month so far from the recorder's hourly statistics."""
        if "recorder" not in self.hass.config.components:
            return
        # Imported here because the recorder is an optional dependency.
        from homeassistant.components.recorder import get_instance  # noqa: PLC0415
        from homeassistant.components.recorder.statistics import (  # noqa: PLC0415
            statistics_during_period,
        )

        month_start, _ = month_bounds(now, self._tz)
        try:
            statistics = await get_instance(self.hass).async_add_executor_job(
                statistics_during_period,
                self.hass,
                dt_util.utc_from_timestamp(month_start),
                None,
                {self.energy_sensor},
                "hour",
                {"energy": UnitOfEnergy.KILO_WATT_HOUR},
                {"change"},
            )
        except Exception:  # noqa: BLE001 - backfill is best effort
            _LOGGER.debug("Reading statistics for backfill failed", exc_info=True)
            return

        added = 0.0
        for row in statistics.get(self.energy_sensor, []):
            change = row.get("change")
            if change is None or change <= 0:
                continue
            hour_start = int(row["start"])
            slots = [hour_start + index * SLOT_SECONDS for index in range(4)]
            if any(slot in self._consumption for slot in slots):
                continue
            for slot in slots:
                self._consumption[slot] = change / 4
            added += change
        if added:
            _LOGGER.info(
                "Backfilled %.2f kWh of this month's consumption for %s from "
                "long-term statistics",
                added,
                self.energy_sensor,
            )

    # Prices

    async def _async_refresh_prices(
        self, now: datetime, *, force_full: bool = False
    ) -> None:
        month_start, _ = month_bounds(now, self._tz)
        local_now = now.astimezone(self._tz)
        today = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = today + timedelta(days=2)

        full = (
            force_full
            or self._last_full_refresh is None
            or now - self._last_full_refresh >= FULL_REFRESH_INTERVAL
        )
        if full:
            # The previous month is needed only until its result is final.
            first = month_start
            if self._month != month_key(now, self._tz):
                first, _ = self._previous_month_bounds(month_start)
            start = dt_util.utc_from_timestamp(first)
        else:
            start = today

        try:
            prices = await fetch_prices(
                async_get_clientsession(self.hass), start, end
            )
        except PriceApiError as err:
            _LOGGER.warning("Could not fetch spot prices: %s", err)
            return

        self._prices.update(prices)
        self._prices_updated = now
        if full:
            self._last_full_refresh = now

    def _needs_price_refresh(self, now: datetime) -> bool:
        if slot_start(now.timestamp()) not in self._prices:
            return True
        if (
            self._last_full_refresh is None
            or now - self._last_full_refresh >= FULL_REFRESH_INTERVAL
        ):
            return True
        local_now = now.astimezone(self._tz)
        if local_now.hour >= TOMORROW_PRICES_AVAILABLE_HOUR:
            tomorrow_noon = (local_now + timedelta(days=1)).replace(
                hour=12, minute=0, second=0, microsecond=0
            )
            return int(tomorrow_noon.timestamp()) not in self._prices
        return False

    async def _handle_tick(self, _: datetime) -> None:
        now = dt_util.utcnow()
        if self._needs_price_refresh(now):
            await self._async_refresh_prices(now)
        self._roll_month_if_needed(now)
        self.async_set_updated_data(self._snapshot(now))

    # Calculation

    @callback
    def _roll_month_if_needed(self, now: datetime) -> None:
        """Finalize the previous month when the calendar month has changed."""
        current = month_key(now, self._tz)
        if current == self._month:
            return

        month_start, _ = month_bounds(now, self._tz)
        self._finalize_previous_month(month_start)
        self._month = current

        # The previous month is kept so that a reading arriving just after
        # the change can still be added to its final figure.
        keep_from, _ = self._previous_month_bounds(month_start)
        self._consumption = {
            ts: v for ts, v in self._consumption.items() if ts >= keep_from
        }
        self._prices = {
            ts: price for ts, price in self._prices.items() if ts >= keep_from
        }
        self._schedule_save()

    def _previous_month_bounds(self, month_start: int) -> tuple[int, int]:
        return month_bounds(dt_util.utc_from_timestamp(month_start - 1), self._tz)

    @callback
    def _finalize_previous_month(self, month_start: int) -> None:
        """Calculate the final impact of the month before month_start."""
        previous_start, previous_end = self._previous_month_bounds(month_start)
        label = month_key(dt_util.utc_from_timestamp(previous_start), self._tz)
        already_final = self._previous.get("month") == label

        consumption = {
            ts: v
            for ts, v in self._consumption.items()
            if previous_start <= ts < previous_end
        }
        result = compute_impact(
            consumption,
            self._prices,
            previous_start,
            previous_end,
            self.formula.resolution,
        )
        if result.impact is None:
            # Never replace an earlier result with nothing, e.g. when the
            # prices of the old month are no longer in memory.
            if not already_final:
                self._previous = {"month": label}
            return

        impact = result.impact * self._price_multiplier
        self._previous = {
            "month": label,
            "impact": impact,
            "consumption": result.consumption,
            "impact_cost": impact * result.consumption / 100,
        }

    def _chart_data(self, now: datetime) -> dict[str, Any]:
        """Quarter-hour prices with VAT for today and tomorrow, for charts."""
        today = now.astimezone(self._tz).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        cache_key = (today, self._prices_updated)
        if self._series_cache is not None and self._series_cache[0] == cache_key:
            return self._series_cache[1]

        first = int(today.timestamp())
        tomorrow = int((today + timedelta(days=1)).timestamp())
        last = int((today + timedelta(days=2)).timestamp())
        series: list[dict[str, Any]] = []
        today_values: list[float] = []
        for slot in range(first, last, SLOT_SECONDS):
            if (price := self._prices.get(slot)) is None:
                continue
            value = round(price * self._vat_multiplier, 3)
            series.append(
                {
                    "start": datetime.fromtimestamp(slot, self._tz).isoformat(),
                    "end": datetime.fromtimestamp(
                        slot + SLOT_SECONDS, self._tz
                    ).isoformat(),
                    "value": value,
                }
            )
            if slot < tomorrow:
                today_values.append(value)

        data: dict[str, Any] = {
            "price_series": series,
            "today_average": (
                round(sum(today_values) / len(today_values), 3)
                if today_values
                else None
            ),
            "today_min": min(today_values, default=None),
            "today_max": max(today_values, default=None),
            "tomorrow_available": tomorrow + 12 * 3600 in self._prices,
        }
        for prefix, day_start, day_end in (
            ("cheapest", first, tomorrow),
            ("tomorrow_cheapest", tomorrow, last),
        ):
            period = cheapest_period(
                self._prices, day_start, day_end, self._cheap_period_slots
            )
            if period is None:
                continue
            period_start, average = period
            data[f"{prefix}_start"] = dt_util.utc_from_timestamp(period_start)
            data[f"{prefix}_end"] = dt_util.utc_from_timestamp(
                period_start + self._cheap_period_slots * SLOT_SECONDS
            )
            data[f"{prefix}_average"] = round(average * self._vat_multiplier, 3)
        self._series_cache = (cache_key, data)
        return data

    @callback
    def _snapshot(self, now: datetime) -> Snapshot:
        month_start, month_end = month_bounds(now, self._tz)
        # Month to date: everything up to the end of the current period.
        step = self.formula.resolution * 60
        elapsed_end = min(
            month_end,
            month_start + ((int(now.timestamp()) - month_start) // step + 1) * step,
        )
        result = compute_impact(
            self._consumption,
            self._prices,
            month_start,
            elapsed_end,
            self.formula.resolution,
        )
        multiplier = self._price_multiplier

        def with_vat(value: float | None) -> float | None:
            return None if value is None else value * multiplier

        impact = with_vat(result.impact)
        average_price = with_vat(result.average_price)

        effective_price: float | None = None
        impact_cost: float | None = None
        energy_cost: float | None = None
        total_cost: float | None = None
        if impact is not None:
            effective_price = self.fixed_price + impact
            if self.formula.floor_zero:
                effective_price = max(0.0, effective_price)
            impact_cost = (
                (effective_price - self.fixed_price) * result.consumption / 100
            )
            energy_cost = effective_price * result.consumption / 100
            total_cost = energy_cost + self.base_fee

        period_now = month_start + (int(now.timestamp()) - month_start) // step * step
        current = compute_impact(
            {}, self._prices, period_now, period_now + step, self.formula.resolution
        )
        current_price = with_vat(current.average_price)
        difference = (
            None
            if current_price is None or average_price is None
            else current_price - average_price
        )

        chart = self._chart_data(now)
        today = now.astimezone(self._tz).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        cheapest_start = chart.get("cheapest_start")
        cheapest_end = chart.get("cheapest_end")
        extra_costs = self.transfer_price + self.electricity_tax

        return Snapshot(
            month=self._month,
            impact=impact,
            weighted_average=with_vat(result.weighted_average),
            average_price=average_price,
            consumption=result.consumption,
            effective_price=effective_price,
            impact_cost=impact_cost,
            energy_cost=energy_cost,
            total_cost=total_cost,
            current_price=current_price,
            current_price_difference=difference,
            previous_month=self._previous.get("month"),
            previous_impact=self._previous.get("impact"),
            previous_consumption=self._previous.get("consumption"),
            previous_impact_cost=self._previous.get("impact_cost"),
            prices_updated=self._prices_updated,
            quarter_price=(
                None
                if (quarter := self._prices.get(slot_start(now.timestamp()))) is None
                else quarter * self._vat_multiplier
            ),
            total_price=(
                None if effective_price is None else effective_price + extra_costs
            ),
            energy_dashboard_price=(
                None
                if difference is None
                else (self.fixed_price + difference + extra_costs) / 100
            ),
            cheaper_than_average=None if difference is None else difference < 0,
            price_rank=price_rank(
                self._prices,
                slot_start(now.timestamp()),
                int(today.timestamp()),
                int((today + timedelta(days=1)).timestamp()),
            ),
            cheapest_active=(
                None
                if cheapest_start is None or cheapest_end is None
                else cheapest_start <= now < cheapest_end
            ),
            **chart,
        )

    def diagnostics(self) -> dict[str, Any]:
        """Return a summary of the internal state for troubleshooting."""
        return {
            "month": self._month,
            "formula": {
                "resolution": self.formula.resolution,
                "include_vat": self.formula.include_vat,
                "floor_zero": self.formula.floor_zero,
            },
            "consumption_slots": len(self._consumption),
            "consumption_kwh": sum(self._consumption.values()),
            "last_reading": self._tracker.last_value,
            "last_reading_time": self._tracker.last_ts,
            "backfilled": self._backfilled,
            "price_slots": len(self._prices),
            "first_price": min(self._prices, default=None),
            "last_price": max(self._prices, default=None),
            "prices_updated": self._prices_updated,
            "last_full_refresh": self._last_full_refresh,
            "previous": self._previous,
        }
