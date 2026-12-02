"""Remote entity for ViewSonic commercial displays.

Exposes the display's keypad, number keys, volume, mute and power through
`remote.send_command`, so it works with remote cards and dashboards.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from typing import Any

from homeassistant.components.remote import (  # type: ignore
    ATTR_DELAY_SECS,
    ATTR_NUM_REPEATS,
    DEFAULT_DELAY_SECS,
    RemoteEntity,
)
from homeassistant.core import HomeAssistant  # type: ignore
from homeassistant.exceptions import ServiceValidationError  # type: ignore
from homeassistant.helpers.entity_platform import AddEntitiesCallback  # type: ignore

from . import lfd
from .coordinator import DisplayCoordinator, ViewSonicConfigEntry
from .entity import DisplayEntity

# Alternative names, including the Android TV style key codes
ALIASES = {
    "ok": "enter",
    "select": "enter",
    "center": "enter",
    "back": "exit",
    "source": "input",
    "dpad_up": "up",
    "dpad_down": "down",
    "dpad_left": "left",
    "dpad_right": "right",
    "dpad_center": "enter",
    "volume_mute": "mute",
    "power_toggle": "power",
    **{f"key_{digit}": str(digit) for digit in range(10)},
}


def _commands(
    coordinator: DisplayCoordinator,
) -> dict[str, Callable[[], Awaitable[None]]]:
    """Command name -> coroutine function sending it."""

    def send(command: str, value: str) -> Callable[[], Awaitable[None]]:
        return lambda: coordinator.async_send(command, value)

    return {
        **{
            name: send(lfd.SET_KEYPAD, value) for name, value in lfd.KEYPAD_KEYS.items()
        },
        **{str(digit): send(lfd.SET_NUMBER_KEY, f"{digit:03d}") for digit in range(10)},
        "volume_up": lambda: coordinator.async_volume_step(up=True),
        "volume_down": lambda: coordinator.async_volume_step(up=False),
        "mute": coordinator.async_toggle_mute,
        "power": coordinator.async_toggle_power,
    }


def _normalize(command: str) -> str:
    name = command.strip().lower().replace("-", "_").replace(" ", "_")
    return ALIASES.get(name, name)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ViewSonicConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([DisplayRemote(entry.runtime_data)])


class DisplayRemote(DisplayEntity, RemoteEntity):
    """Remote control of a ViewSonic commercial display."""

    _attr_name = "Remote"
    _attr_icon = "mdi:remote-tv"

    def __init__(self, coordinator: DisplayCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_id}_remote"
        self._commands = _commands(coordinator)

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data["power"])

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_turn_on()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_turn_off()

    async def async_send_command(self, command: Iterable[str], **kwargs: Any) -> None:
        commands = list(command)
        names = [_normalize(name) for name in commands]
        if unknown := [
            original
            for original, name in zip(commands, names)
            if name not in self._commands
        ]:
            raise ServiceValidationError(
                f"Unknown command(s) {', '.join(unknown)}. "
                f"Supported commands: {', '.join(self._commands)}"
            )

        num_repeats = kwargs.get(ATTR_NUM_REPEATS, 1)
        delay = kwargs.get(ATTR_DELAY_SECS, DEFAULT_DELAY_SECS)

        first = True
        for _ in range(num_repeats):
            for name in names:
                if not first and delay:
                    await asyncio.sleep(delay)
                first = False
                await self._commands[name]()
