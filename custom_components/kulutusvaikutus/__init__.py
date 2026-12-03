"""The Kulutusvaikutus integration.

Calculates the consumption impact of Finnish hybrid electricity contracts
in real time from an energy sensor and day-ahead spot prices.
"""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN, STORAGE_VERSION
from .coordinator import KulutusvaikutusConfigEntry, KulutusvaikutusCoordinator

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(
    hass: HomeAssistant, entry: KulutusvaikutusConfigEntry
) -> bool:
    """Set up Kulutusvaikutus from a config entry."""
    coordinator = KulutusvaikutusCoordinator(hass, entry)
    await coordinator.async_setup()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: KulutusvaikutusConfigEntry
) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_shutdown()
    return unloaded


async def async_remove_entry(
    hass: HomeAssistant, entry: KulutusvaikutusConfigEntry
) -> None:
    """Remove the stored consumption data of a deleted entry."""
    store: Store[dict] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
    await store.async_remove()


async def _async_reload_entry(
    hass: HomeAssistant, entry: KulutusvaikutusConfigEntry
) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
