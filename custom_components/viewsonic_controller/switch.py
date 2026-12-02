"""Switch entities for ViewSonic commercial displays."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import (  # type: ignore
    SwitchEntity,
    SwitchEntityDescription,
)
from homeassistant.const import STATE_OFF, STATE_ON, EntityCategory  # type: ignore
from homeassistant.core import HomeAssistant  # type: ignore
from homeassistant.helpers.entity_platform import AddEntitiesCallback  # type: ignore
from homeassistant.helpers.restore_state import RestoreEntity  # type: ignore

from . import lfd
from .coordinator import ViewSonicConfigEntry
from .entity import DisplayEntity


@dataclass(frozen=True, kw_only=True)
class DisplaySwitchDescription(SwitchEntityDescription):
    # Set command; the state is polled as the setting with the same key
    command: str


SWITCHES = [
    DisplaySwitchDescription(
        key="backlight", name="Backlight", command="(", icon="mdi:lightbulb-on-outline"
    ),
    DisplaySwitchDescription(
        key="freeze", name="Freeze picture", command="*", icon="mdi:snowflake"
    ),
    DisplaySwitchDescription(
        key="power_lock",
        name="Lock power",
        command="4",
        icon="mdi:power-plug-off",
        entity_category=EntityCategory.CONFIG,
    ),
    DisplaySwitchDescription(
        key="button_lock",
        name="Lock buttons",
        command="8",
        icon="mdi:gesture-tap-button",
        entity_category=EntityCategory.CONFIG,
    ),
    DisplaySwitchDescription(
        key="menu_lock",
        name="Lock menu",
        command=">",
        icon="mdi:menu",
        entity_category=EntityCategory.CONFIG,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ViewSonicConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        DisplaySwitch(entry.runtime_data, description) for description in SWITCHES
    )


class DisplaySwitch(DisplayEntity, SwitchEntity, RestoreEntity):
    entity_description: DisplaySwitchDescription

    def __init__(self, coordinator, description: DisplaySwitchDescription) -> None:
        super().__init__(coordinator, description)
        # Shown until the display reports a value
        self._restored_is_on: bool | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last and last.state in (STATE_ON, STATE_OFF):
            self._restored_is_on = last.state == STATE_ON

    @property
    def is_on(self) -> bool | None:
        value = self.settings.get(self.entity_description.key)
        if value is None:
            return self._restored_is_on
        return value == lfd.ON

    async def _async_set(self, on: bool) -> None:
        description = self.entity_description
        await self.coordinator.async_set_setting(
            description.key, description.command, lfd.ON if on else lfd.OFF
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_set(False)
