"""Tests for the pure calculation logic.

The module is loaded by path so the tests run without Home Assistant:
    pytest tests            or            python3 tests/test_calc.py
"""

from datetime import UTC, datetime
import importlib.util
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

_PATH = (
    Path(__file__).parent.parent / "custom_components" / "kulutusvaikutus" / "calc.py"
)
_SPEC = importlib.util.spec_from_file_location("kulutusvaikutus_calc", _PATH)
calc = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = calc
_SPEC.loader.exec_module(calc)

HELSINKI = ZoneInfo("Europe/Helsinki")
Q = calc.SLOT_SECONDS


def approx(a, b, tolerance=1e-9):
    return abs(a - b) < tolerance


def test_month_bounds_follow_finnish_time():
    # 30.11.2026 23:30 Finnish time is still November even though it is
    # 21:30 UTC, and 1.12. 00:00 Finnish time is 30.11. 22:00 UTC.
    moment = datetime(2026, 11, 30, 21, 30, tzinfo=UTC)
    start, end = calc.month_bounds(moment, HELSINKI)
    assert start == int(datetime(2026, 10, 31, 22, 0, tzinfo=UTC).timestamp())
    assert end == int(datetime(2026, 11, 30, 22, 0, tzinfo=UTC).timestamp())
    assert calc.month_key(moment, HELSINKI) == "2026-11"
    assert (
        calc.month_key(datetime(2026, 11, 30, 22, 0, tzinfo=UTC), HELSINKI)
        == "2026-12"
    )


def test_month_bounds_across_dst_change():
    # October 2026 has 31 days and one extra hour (DST ends 25.10.).
    start, end = calc.month_bounds(datetime(2026, 10, 15, tzinfo=UTC), HELSINKI)
    assert (end - start) == 31 * 24 * 3600 + 3600


def test_impact_matches_oomi_formula():
    # Four quarters: consumption 1, 1, 1, 5 kWh at 2, 4, 6, 20 c/kWh.
    consumption = {0: 1.0, Q: 1.0, 2 * Q: 1.0, 3 * Q: 5.0}
    prices = {0: 2.0, Q: 4.0, 2 * Q: 6.0, 3 * Q: 20.0}
    result = calc.compute_impact(consumption, prices, 0, 4 * Q, 15)
    # A = 2 + 4 + 6 + 100 = 112, B = 8, C = 8  ->  14 - 8 = 6
    assert approx(result.weighted_average, 14.0)
    assert approx(result.average_price, 8.0)
    assert approx(result.impact, 6.0)
    assert approx(result.consumption, 8.0)
    assert result.periods == 4


def test_flat_consumption_gives_zero_impact():
    prices = {i * Q: float(i) for i in range(96)}
    consumption = {i * Q: 0.25 for i in range(96)}
    result = calc.compute_impact(consumption, prices, 0, 96 * Q, 15)
    assert approx(result.impact, 0.0)


def test_cheap_hours_give_negative_impact():
    prices = {0: 1.0, Q: 1.0, 2 * Q: 10.0, 3 * Q: 10.0}
    consumption = {0: 2.0, Q: 2.0}
    result = calc.compute_impact(consumption, prices, 0, 4 * Q, 15)
    assert approx(result.impact, 1.0 - 5.5)


def test_hourly_resolution_averages_quarters():
    # Hour 1 prices average 5, hour 2 average 15.
    prices = {i * Q: p for i, p in enumerate([2, 4, 6, 8, 12, 14, 16, 18])}
    # All of hour 1's consumption is in its most expensive quarter, which
    # must not matter with hourly resolution.
    consumption = {3 * Q: 3.0, 4 * Q: 1.0}
    hourly = calc.compute_impact(consumption, prices, 0, 8 * Q, 60)
    assert approx(hourly.average_price, 10.0)
    assert approx(hourly.weighted_average, (3 * 5 + 1 * 15) / 4)
    assert approx(hourly.impact, 7.5 - 10.0)
    assert hourly.periods == 2

    quarterly = calc.compute_impact(consumption, prices, 0, 8 * Q, 15)
    assert approx(quarterly.weighted_average, (3 * 8 + 1 * 12) / 4)


def test_only_the_requested_period_is_used():
    prices = {0: 1.0, Q: 3.0, 2 * Q: 100.0}
    consumption = {0: 1.0, Q: 1.0, 2 * Q: 50.0}
    result = calc.compute_impact(consumption, prices, 0, 2 * Q, 15)
    assert approx(result.average_price, 2.0)
    assert approx(result.consumption, 2.0)
    assert approx(result.impact, 0.0)


def test_missing_data_gives_no_impact():
    assert calc.compute_impact({0: 1.0}, {}, 0, Q, 15).impact is None
    no_consumption = calc.compute_impact({}, {0: 5.0}, 0, Q, 15)
    assert no_consumption.impact is None
    assert approx(no_consumption.average_price, 5.0)


def test_unpriced_consumption_is_left_out_of_the_weighting():
    prices = {0: 2.0, Q: 4.0}
    consumption = {0: 1.0, Q: 1.0, 2 * Q: 10.0}
    result = calc.compute_impact(consumption, prices, 0, 3 * Q, 15)
    assert approx(result.weighted_average, 3.0)
    assert approx(result.consumption, 12.0)


def test_distribute_spreads_evenly_over_time():
    # 30 minutes starting 5 minutes before a quarter boundary.
    start = Q - 300
    parts = calc.distribute(3.0, start, start + 1800)
    assert approx(sum(parts.values()), 3.0)
    assert approx(parts[0], 3.0 * 300 / 1800)
    assert approx(parts[Q], 3.0 * 900 / 1800)
    assert approx(parts[2 * Q], 3.0 * 600 / 1800)


def test_distribute_within_one_slot():
    assert calc.distribute(1.5, 10, 20) == {0: 1.5}
    assert calc.distribute(1.5, 20, 20) == {0: 1.5}
    assert calc.distribute(0, 10, 20) == {}


def test_tracker_first_reading_is_only_a_baseline():
    tracker = calc.EnergyTracker()
    assert tracker.add_reading(1000.0, 100) == {}
    assert tracker.add_reading(1000.5, 200) == {0: 0.5}


def test_tracker_restores_baseline_and_spreads_downtime():
    tracker = calc.EnergyTracker(last_value=100.0, last_ts=0)
    parts = tracker.add_reading(104.0, 4 * Q)
    assert parts == {0: 1.0, Q: 1.0, 2 * Q: 1.0, 3 * Q: 1.0}


def test_tracker_meter_reset_does_not_add_consumption():
    tracker = calc.EnergyTracker(last_value=50.0, last_ts=0)
    assert tracker.add_reading(0.0, 10) == {}
    assert approx(sum(tracker.add_reading(0.4, 20).values()), 0.4)
    # Long after the reset the old level is forgotten.
    later = 20 + calc.GLITCH_WINDOW_SECONDS + 1
    assert approx(sum(tracker.add_reading(60.0, later).values()), 59.6)


def test_tracker_glitch_to_zero_is_not_counted():
    tracker = calc.EnergyTracker(last_value=12345.0, last_ts=0)
    assert tracker.add_reading(0.0, 10) == {}
    # The meter comes back at its old level plus real consumption.
    assert approx(sum(tracker.add_reading(12345.2, 20).values()), 0.2)
    assert approx(sum(tracker.add_reading(12345.5, 30).values()), 0.3)


def test_tracker_ignores_absurdly_long_gaps():
    tracker = calc.EnergyTracker(last_value=1.0, last_ts=0)
    assert tracker.add_reading(500.0, calc.MAX_GAP_SECONDS + 1) == {}
    assert tracker.last_value == 500.0


def test_price_rank():
    prices = {0: 5.0, Q: 1.0, 2 * Q: 3.0, 3 * Q: 3.0, 4 * Q: 0.5}
    assert calc.price_rank(prices, Q, 0, 4 * Q) == 1
    assert calc.price_rank(prices, 2 * Q, 0, 4 * Q) == 2
    assert calc.price_rank(prices, 3 * Q, 0, 4 * Q) == 2
    assert calc.price_rank(prices, 0, 0, 4 * Q) == 4
    # The cheaper quarter outside the day does not count.
    assert calc.price_rank(prices, 4 * Q, 0, 4 * Q) == 1
    assert calc.price_rank(prices, 9 * Q, 0, 4 * Q) is None


def test_cheapest_period():
    prices = {i * Q: p for i, p in enumerate([5, 4, 1, 2, 6, 1, 2, 9])}
    start, average = calc.cheapest_period(prices, 0, 8 * Q, 2)
    assert start == 2 * Q
    assert approx(average, 1.5)
    # A run must fit inside the range and have every price.
    assert calc.cheapest_period(prices, 0, 8 * Q, 8)[0] == 0
    assert calc.cheapest_period(prices, 0, 8 * Q, 9) is None
    del prices[3 * Q]
    assert calc.cheapest_period(prices, 0, 8 * Q, 2)[0] == 5 * Q
    assert calc.cheapest_period({}, 0, 8 * Q, 2) is None


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
    print(f"{len(tests)} tests passed")
