"""Clients for Finnish day-ahead spot prices.

Both sources return quarter-hour prices of the FI price area in EUR/MWh
without VAT. Prices are converted to c/kWh keyed by epoch seconds.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import logging
from zoneinfo import ZoneInfo

import aiohttp

_LOGGER = logging.getLogger(__name__)

SAHKOTIN_URL = "https://sahkotin.fi/prices"
NORDPOOL_URL = "https://dataportal-api.nordpoolgroup.com/api/DayAheadPrices"
NORDPOOL_TIME_ZONE = ZoneInfo("Europe/Oslo")

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)
EUR_PER_MWH_TO_CENTS_PER_KWH = 0.1


class PriceApiError(Exception):
    """Raised when spot prices cannot be fetched from any source."""


def _parse_time(value: str) -> int:
    return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())


def _format_time(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")


async def _fetch_sahkotin(
    session: aiohttp.ClientSession, start: datetime, end: datetime
) -> dict[int, float]:
    url = (
        f"{SAHKOTIN_URL}?quarter"
        f"&start={_format_time(start)}&end={_format_time(end)}"
    )
    async with session.get(url, timeout=REQUEST_TIMEOUT) as response:
        response.raise_for_status()
        payload = await response.json(content_type=None)
    return {
        _parse_time(row["date"]): float(row["value"]) * EUR_PER_MWH_TO_CENTS_PER_KWH
        for row in payload["prices"]
    }


async def _fetch_nordpool(
    session: aiohttp.ClientSession, start: datetime, end: datetime
) -> dict[int, float]:
    prices: dict[int, float] = {}
    day = start.astimezone(NORDPOOL_TIME_ZONE).date()
    last_day = end.astimezone(NORDPOOL_TIME_ZONE).date()
    while day <= last_day:
        params = {
            "date": day.isoformat(),
            "market": "DayAhead",
            "deliveryArea": "FI",
            "currency": "EUR",
        }
        async with session.get(
            NORDPOOL_URL, params=params, timeout=REQUEST_TIMEOUT
        ) as response:
            # 204 means the day has not been published yet.
            if response.status == 200:
                payload = await response.json(content_type=None)
                for row in payload.get("multiAreaEntries", []):
                    value = row.get("entryPerArea", {}).get("FI")
                    if value is not None:
                        prices[_parse_time(row["deliveryStart"])] = (
                            float(value) * EUR_PER_MWH_TO_CENTS_PER_KWH
                        )
            elif response.status != 204:
                response.raise_for_status()
        day += timedelta(days=1)
    return prices


async def fetch_prices(
    session: aiohttp.ClientSession, start: datetime, end: datetime
) -> dict[int, float]:
    """Return spot prices (c/kWh, VAT 0 %) for quarter hours in [start, end)."""
    errors: list[str] = []
    for name, fetcher in (
        ("sahkotin.fi", _fetch_sahkotin),
        ("Nord Pool", _fetch_nordpool),
    ):
        try:
            prices = await fetcher(session, start, end)
        except (aiohttp.ClientError, asyncio.TimeoutError, KeyError, ValueError) as err:
            errors.append(f"{name}: {err!r}")
            _LOGGER.debug("Fetching prices from %s failed: %r", name, err)
            continue
        if prices:
            first, last = int(start.timestamp()), int(end.timestamp())
            return {ts: price for ts, price in prices.items() if first <= ts < last}
        errors.append(f"{name}: no data")
    raise PriceApiError("; ".join(errors))
