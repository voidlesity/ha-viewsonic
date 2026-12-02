"""Number entities (picture and audio levels) for ViewSonic commercial displays."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (  # type: ignore
    NumberEntityDescription,
    NumberMode,
    RestoreNumber,
)
from homeassistant.const import EntityCategory  # type: ignore
from homeassistant.core import HomeAssistant  # type: ignore
from homeassistant.helpers.entity_platform import AddEntitiesCallback  # type: ignore

from .coordinator import ViewSonicConfigEntry
from .entity import DisplayEntity


@dataclass(frozen=True, kw_only=True)
class DisplayNumberDescription(NumberEntityDescription):
    command: str
    cmd_type: str = "s"
    # Whether the display can report the value (polled as the setting with the same key)
    readable: bool = True
    native_min_value: float = 0
    native_max_value: float = 100
    native_step: float = 1
    mode: NumberMode = NumberMode.SLIDER
    entity_category: EntityCategory | None = EntityCategory.CONFIG


NUMBERS = [
    DisplayNumberDescription(
        key="brightness",
        name="Picture brightness",
        command="$",
        icon="mdi:brightness-6",
    ),
    DisplayNumberDescription(
        key="contrast", name="Picture contrast", command="#", icon="mdi:contrast-box"
    ),
    DisplayNumberDescription(
        key="color", name="Picture color", command="&", icon="mdi:palette"
    ),
    DisplayNumberDescription(
        key="tint", name="Picture tint", command="'", icon="mdi:format-color-fill"
    ),
    DisplayNumberDescription(
        key="backlight_level",
        name="Picture backlight",
        command="B",
        cmd_type="A",
        icon="mdi:television-ambient-light",
    ),
    DisplayNumberDescription(
        key="bass", name="Audio bass", command=".", icon="mdi:speaker", readable=False
    ),
    DisplayNumberDescription(
        key="treble",
        name="Audio treble",
        command="/",
        icon="mdi:music-clef-treble",
        readable=False,
    ),
    DisplayNumberDescription(
        key="balance",
        name="Audio balance",
        command="0",
        icon="mdi:scale-balance",
        readable=False,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ViewSonicConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        DisplayNumber(entry.runtime_data, description) for description in NUMBERS
    )


class DisplayNumber(DisplayEntity, RestoreNumber):
    entity_description: DisplayNumberDescription

    def __init__(self, coordinator, description: DisplayNumberDescription) -> None:
        super().__init__(coordinator, description)
        # Values the display can't report are shown as last set
        self._attr_assumed_state = not description.readable
        # Shown until the display reports a value
        self._last_value: float | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if last := await self.async_get_last_number_data():
            self._last_value = last.native_value

    @property
    def native_value(self) -> float | None:
        if self.entity_description.readable:
            value = self.settings.get(self.entity_description.key)
            if value and value.isdigit():
                return int(value)
        return self._last_value

    async def async_set_native_value(self, value: float) -> None:
        description = self.entity_description
        raw = f"{int(value):03d}"
        if description.readable:
            await self.coordinator.async_set_setting(
                description.key, description.command, raw, description.cmd_type
            )
        else:
            await self.coordinator.async_send(
                description.command, raw, description.cmd_type
            )
            self._last_value = int(value)
            self.async_write_ha_state()
