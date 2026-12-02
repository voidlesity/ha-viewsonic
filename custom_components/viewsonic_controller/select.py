"""Select entities for ViewSonic commercial displays."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.select import (  # type: ignore
    SelectEntity,
    SelectEntityDescription,
)
from homeassistant.const import EntityCategory  # type: ignore
from homeassistant.core import HomeAssistant  # type: ignore
from homeassistant.helpers.entity_platform import AddEntitiesCallback  # type: ignore
from homeassistant.helpers.restore_state import RestoreEntity  # type: ignore

from .coordinator import ViewSonicConfigEntry
from .entity import DisplayEntity


@dataclass(frozen=True, kw_only=True)
class DisplaySelectDescription(SelectEntityDescription):
    command: str
    # Protocol value -> option
    values: dict[str, str]
    # Whether the display can report the value (polled as the setting with the same key)
    readable: bool = False
    entity_category: EntityCategory | None = EntityCategory.CONFIG


SELECTS = [
    DisplaySelectDescription(
        key="picture_size",
        name="Picture size",
        command="1",
        values={"000": "Full (16:9)", "001": "Normal (4:3)", "002": "Real (1:1)"},
        icon="mdi:aspect-ratio",
    ),
    DisplaySelectDescription(
        key="color_mode",
        name="Picture color mode",
        command=")",
        values={"000": "Normal", "001": "Warm", "002": "Cold", "003": "Personal"},
        icon="mdi:palette-swatch",
    ),
    DisplaySelectDescription(
        key="remote_control",
        name="System remote control",
        command="B",
        values={"000": "Disabled", "001": "Enabled", "002": "Pass through"},
        icon="mdi:remote-tv",
        readable=True,
    ),
    DisplaySelectDescription(
        key="osd_language",
        name="System menu language",
        command="2",
        values={"000": "English", "001": "French", "002": "Spanish"},
        icon="mdi:translate",
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ViewSonicConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        DisplaySelect(entry.runtime_data, description) for description in SELECTS
    )


class DisplaySelect(DisplayEntity, SelectEntity, RestoreEntity):
    entity_description: DisplaySelectDescription

    def __init__(self, coordinator, description: DisplaySelectDescription) -> None:
        super().__init__(coordinator, description)
        self._attr_options = list(description.values.values())
        self._codes = {option: value for value, option in description.values.items()}
        # Values the display can't report are shown as last set
        self._attr_assumed_state = not description.readable
        # Shown until the display reports a value
        self._last_option: str | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last and last.state in self._codes:
            self._last_option = last.state

    @property
    def current_option(self) -> str | None:
        description = self.entity_description
        if description.readable:
            value = self.settings.get(description.key)
            if (option := description.values.get(value)) is not None:
                return option
        return self._last_option

    async def async_select_option(self, option: str) -> None:
        description = self.entity_description
        value = self._codes[option]
        if description.readable:
            await self.coordinator.async_set_setting(
                description.key, description.command, value
            )
        else:
            await self.coordinator.async_send(description.command, value)
            self._last_option = option
            self.async_write_ha_state()
