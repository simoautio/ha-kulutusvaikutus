"""Fixtures for tests that run the integration inside Home Assistant."""

from unittest.mock import patch

import pytest

SLOT = 15 * 60
CHEAP = 2.0
EXPENSIVE = 6.0


def fake_price(ts: int) -> float:
    """Spot price without VAT: cheap for the first half of every hour."""
    return CHEAP if ts % 3600 < 1800 else EXPENSIVE


@pytest.fixture
def integration(enable_custom_integrations):
    """Make the integration loadable and replace the price API."""

    async def fetch(session, start, end):
        first = int(start.timestamp()) // SLOT * SLOT
        return {
            ts: fake_price(ts) for ts in range(first, int(end.timestamp()), SLOT)
        }

    with patch(
        "custom_components.kulutusvaikutus.coordinator.fetch_prices",
        side_effect=fetch,
    ) as mock:
        yield mock
