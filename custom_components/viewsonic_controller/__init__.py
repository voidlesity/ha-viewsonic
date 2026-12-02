"""ViewSonic projector and commercial display integration."""

from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant  # type: ignore
from homeassistant.helpers import device_registry as dr  # type: ignore
from homeassistant.helpers import entity_registry as er  # type: ignore

from .const import CONF_HOST, DOMAIN, host_unique_id
from .coordinator import ViewSonicConfigEntry, create_coordinator

_LOGGER = logging.getLogger(__name__)


def _async_migrate_host(hass: HomeAssistant, entry: ViewSonicConfigEntry) -> None:
    """Move the device and entities over to new unique IDs after a host change.

    Unique IDs are derived from the host, so without this every entity would be
    recreated (losing its history and customisations) when the host is changed.
    """
    host = entry.data[CONF_HOST]
    new_id = host_unique_id(host)
    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)

    for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
        old_id = next(
            (value for domain, value in device.identifiers if domain == DOMAIN), None
        )
        if old_id is None or old_id == new_id:
            continue

        _LOGGER.info("Host changed, migrating unique IDs from %s to %s", old_id, new_id)
        for entity in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
            if entity.unique_id == old_id or entity.unique_id.startswith(f"{old_id}_"):
                ent_reg.async_update_entity(
                    entity.entity_id,
                    new_unique_id=new_id + entity.unique_id[len(old_id) :],
                )
        dev_reg.async_update_device(
            device.id,
            new_identifiers={(DOMAIN, new_id)},
            new_connections={c for c in device.connections if c[0] != DOMAIN}
            | {(DOMAIN, host)},
        )


async def async_setup_entry(hass: HomeAssistant, entry: ViewSonicConfigEntry) -> bool:
    """Set up a ViewSonic device from a config entry."""
    _async_migrate_host(hass, entry)

    coordinator = create_coordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, coordinator.platforms)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ViewSonicConfigEntry) -> bool:
    """Unload a config entry."""
    # The coordinator remembers its platforms, so this works after a model change too
    coordinator = entry.runtime_data
    if unload_ok := await hass.config_entries.async_unload_platforms(
        entry, coordinator.platforms
    ):
        await coordinator.async_shutdown()
    return unload_ok
