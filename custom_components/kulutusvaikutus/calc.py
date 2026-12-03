"""Pure calculation logic for the consumption impact (kulutusvaikutus).

Nothing in this module depends on Home Assistant, which keeps it easy to test.

Time is handled as integer epoch seconds. Consumption and prices are stored
per quarter hour, keyed by the start of the quarter.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

SLOT_SECONDS = 15 * 60
HOUR_SECONDS = 60 * 60

# A reading that drops and returns to its old level within this time is
# treated as a sensor glitch instead of a meter reset.
GLITCH_WINDOW_SECONDS = HOUR_SECONDS
# Consumption is never spread over a gap longer than this.
MAX_GAP_SECONDS = 35 * 24 * HOUR_SECONDS


def slot_start(ts: float) -> int:
    """Return the start of the quarter hour containing ts."""
    return int(ts // SLOT_SECONDS) * SLOT_SECONDS


def month_bounds(moment: datetime, tz: ZoneInfo) -> tuple[int, int]:
    """Return [start, end) of the calendar month containing moment."""
    local = moment.astimezone(tz)
    start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    next_month = (start + timedelta(days=32)).replace(day=1)
    return int(start.timestamp()), int(next_month.timestamp())


def month_key(moment: datetime, tz: ZoneInfo) -> str:
    """Return the calendar month of moment as YYYY-MM."""
    return moment.astimezone(tz).strftime("%Y-%m")


def distribute(
    amount: float, start_ts: float, end_ts: float
) -> dict[int, float]:
    """Spread an amount of energy evenly over time into quarter-hour slots."""
    if amount <= 0:
        return {}
    if end_ts <= start_ts:
        return {slot_start(end_ts): amount}

    duration = end_ts - start_ts
    result: dict[int, float] = {}
    slot = slot_start(start_ts)
    while slot < end_ts:
        overlap = min(end_ts, slot + SLOT_SECONDS) - max(start_ts, slot)
        if overlap > 0:
            result[slot] = amount * overlap / duration
        slot += SLOT_SECONDS
    return result


class EnergyTracker:
    """Turn readings of a cumulative energy meter into per-slot consumption."""

    def __init__(
        self,
        last_value: float | None = None,
        last_ts: float | None = None,
    ) -> None:
        """Initialize the tracker, optionally from a stored baseline."""
        self.last_value = last_value
        self.last_ts = last_ts
        self._drop_from: float | None = None
        self._drop_ts: float = 0
        self._added_since_drop: float = 0

    def add_reading(self, value: float, ts: float) -> dict[int, float]:
        """Record a meter reading and return the consumption it adds."""
        if self.last_value is None or self.last_ts is None:
            self.last_value, self.last_ts = value, ts
            return {}

        previous_value, previous_ts = self.last_value, self.last_ts
        delta = value - previous_value

        if delta < 0:
            # The meter was reset (or glitched). Remember the old level so a
            # quick return to it is not counted as consumption.
            self._drop_from = previous_value
            self._drop_ts = ts
            self._added_since_drop = 0
            self.last_value, self.last_ts = value, ts
            return {}

        self.last_value, self.last_ts = value, ts
        if delta == 0:
            return {}

        if self._drop_from is not None:
            if ts - self._drop_ts > GLITCH_WINDOW_SECONDS:
                self._drop_from = None
            elif value >= self._drop_from:
                delta = max(0.0, value - self._drop_from - self._added_since_drop)
                self._drop_from = None
            else:
                self._added_since_drop += delta

        if ts - previous_ts > MAX_GAP_SECONDS:
            return {}
        return distribute(delta, previous_ts, ts)


@dataclass(frozen=True, slots=True)
class ImpactResult:
    """Outcome of the impact formula for one period, prices without VAT."""

    # Consumption weighted average price minus the average price (c/kWh).
    impact: float | None
    # A / B: consumption weighted average spot price (c/kWh).
    weighted_average: float | None
    # C: plain average spot price of the period (c/kWh).
    average_price: float | None
    # All consumption of the period (kWh), priced or not.
    consumption: float
    # Number of calculation periods that had a price.
    periods: int


def _period_values(
    values: Mapping[int, float],
    start: int,
    end: int,
    resolution_minutes: int,
    *,
    average: bool,
) -> dict[int, float]:
    """Combine quarter-hour values into calculation periods."""
    step = resolution_minutes * 60
    sums: dict[int, float] = {}
    counts: dict[int, int] = {}
    for ts, value in values.items():
        if not start <= ts < end:
            continue
        period = start + (ts - start) // step * step
        sums[period] = sums.get(period, 0.0) + value
        counts[period] = counts.get(period, 0) + 1
    if average:
        return {period: sums[period] / counts[period] for period in sums}
    return sums


def compute_impact(
    consumption: Mapping[int, float],
    prices: Mapping[int, float],
    start: int,
    end: int,
    resolution_minutes: int,
) -> ImpactResult:
    """Calculate impact = A / B - C over [start, end).

    A = sum of period consumption * period spot price
    B = total consumption
    C = unweighted average of the period spot prices
    """
    period_prices = _period_values(
        prices, start, end, resolution_minutes, average=True
    )
    period_consumption = _period_values(
        consumption, start, end, resolution_minutes, average=False
    )
    total_consumption = sum(period_consumption.values())

    if not period_prices:
        return ImpactResult(None, None, None, total_consumption, 0)

    average_price = sum(period_prices.values()) / len(period_prices)

    cost = 0.0
    priced_consumption = 0.0
    for period, energy in period_consumption.items():
        price = period_prices.get(period)
        if price is None:
            continue
        cost += energy * price
        priced_consumption += energy

    if priced_consumption <= 0:
        return ImpactResult(
            None, None, average_price, total_consumption, len(period_prices)
        )

    weighted_average = cost / priced_consumption
    return ImpactResult(
        impact=weighted_average - average_price,
        weighted_average=weighted_average,
        average_price=average_price,
        consumption=total_consumption,
        periods=len(period_prices),
    )


def price_rank(
    prices: Mapping[int, float], slot: int, start: int, end: int
) -> int | None:
    """Return the rank of a quarter hour among those in [start, end).

    1 is the cheapest. Quarters with an equal price share the better rank.
    """
    price = prices.get(slot)
    if price is None:
        return None
    return 1 + sum(
        1 for ts, other in prices.items() if start <= ts < end and other < price
    )


def cheapest_period(
    prices: Mapping[int, float], start: int, end: int, slots: int
) -> tuple[int, float] | None:
    """Find the cheapest run of consecutive quarter hours within [start, end).

    Returns the start of the run and its average price, or None when no
    complete run with known prices exists. The earliest run wins a tie.
    """
    if slots <= 0:
        return None
    best: tuple[int, float] | None = None
    first = start
    while first + slots * SLOT_SECONDS <= end:
        values = [
            prices.get(first + index * SLOT_SECONDS) for index in range(slots)
        ]
        if all(value is not None for value in values):
            average = sum(values) / slots  # type: ignore[arg-type]
            if best is None or average < best[1] - 1e-9:
                best = (first, average)
        first += SLOT_SECONDS
    return best
