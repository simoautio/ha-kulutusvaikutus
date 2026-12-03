"""Diagnostics for the Kulutusvaikutus integration."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import KulutusvaikutusConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: KulutusvaikutusConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    return {
        "config": {**entry.data, **entry.options},
        "state": entry.runtime_data.diagnostics(),
    }
