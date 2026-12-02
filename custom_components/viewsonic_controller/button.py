"""Button entities (remote control keys, clock sync) for ViewSonic commercial displays."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.button import (  # type: ignore
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.const import EntityCategory  # type: ignore
from homeassistant.core import HomeAssistant  # type: ignore
from homeassistant.helpers.entity_platform import AddEntitiesCallback  # type: ignore
from homeassistant.util import dt as dt_util  # type: ignore

from . import lfd
from .coordinator import ViewSonicConfigEntry
from .entity import DisplayEntity


@dataclass(frozen=True, kw_only=True)
class DisplayKeyDescription(ButtonEntityDescription):
    # Key name in lfd.KEYPAD_KEYS
    keypad_key: str


KEYS = [
    DisplayKeyDescription(
        key=f"key_{keypad_key}",
        name=f"Remote {label}",
        keypad_key=keypad_key,
        icon=icon,
    )
    for keypad_key, label, icon in (
        ("up", "up", "mdi:arrow-up-bold"),
        ("down", "down", "mdi:arrow-down-bold"),
        ("left", "left", "mdi:arrow-left-bold"),
        ("right", "right", "mdi:arrow-right-bold"),
        ("enter", "OK", "mdi:checkbox-blank-circle"),
        ("input", "input", "mdi:import"),
        ("menu", "menu", "mdi:menu"),
        ("exit", "exit", "mdi:exit-to-app"),
    )
]

SYNC_CLOCK = ButtonEntityDescription(
    key="sync_clock",
    name="System clock sync",
    icon="mdi:clock-check-outline",
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ViewSonicConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[ButtonEntity] = [
        DisplayKeyButton(coordinator, description) for description in KEYS
    ]
    entities.append(DisplaySyncClockButton(coordinator, SYNC_CLOCK))
    async_add_entities(entities)


class DisplayKeyButton(DisplayEntity, ButtonEntity):
    """Simulates a key on the display's remote control / keypad."""

    entity_description: DisplayKeyDescription

    async def async_press(self) -> None:
        await self.coordinator.async_send(
            lfd.SET_KEYPAD, lfd.KEYPAD_KEYS[self.entity_description.keypad_key]
        )


class DisplaySyncClockButton(DisplayEntity, ButtonEntity):
    """Sets the display's clock to Home Assistant's local time."""

    async def async_press(self) -> None:
        now = dt_util.now()
        for command, value in (
            (lfd.SET_DATE, f"Y{now.year % 100:02d}"),
            (lfd.SET_DATE, f"M{now.month:02d}"),
            (lfd.SET_DATE, f"D{now.day:02d}"),
            (lfd.SET_TIME, f"H{now.hour:02d}"),
            (lfd.SET_TIME, f"M{now.minute:02d}"),
            (lfd.SET_TIME, f"S{now.second:02d}"),
        ):
            await self.coordinator.async_send(command, value)
