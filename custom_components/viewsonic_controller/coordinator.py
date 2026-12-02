"""Coordinators that own the connection to a ViewSonic device and poll it.

There is one coordinator per config entry. All entities read their state from it
and send commands through it, so only a single TCP connection is ever used (the
devices don't cope well with several parallel connections).

``ViewSonicCoordinator`` holds everything shared by projectors and commercial
displays (power with an optimistic grace period, volume, mute and source), the
subclasses implement the protocol specific parts.
"""

from __future__ import annotations

import logging
import time
from abc import abstractmethod
from collections.abc import Awaitable
from datetime import timedelta
from typing import Any, ClassVar

from homeassistant.components.media_player import MediaPlayerDeviceClass  # type: ignore
from homeassistant.config_entries import ConfigEntry  # type: ignore
from homeassistant.const import Platform  # type: ignore
from homeassistant.core import HomeAssistant  # type: ignore
from homeassistant.exceptions import HomeAssistantError  # type: ignore
from homeassistant.helpers import device_registry as dr  # type: ignore
from homeassistant.helpers.device_registry import DeviceInfo  # type: ignore
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator  # type: ignore

from . import lfd, projector
from .const import (
    CONF_HOST,
    CONF_MAC,
    CONF_MODEL,
    CONF_NAME,
    CONF_REDUCE_TRAFFIC,
    DEFAULT_DISPLAY_MODEL,
    DEFAULT_NAME,
    DEFAULT_PROJECTOR_MODEL,
    DISPLAY_MODELS,
    DISPLAY_POWER_GRACE,
    DOMAIN,
    PROJECTOR_MODELS,
    PROJECTOR_POWER_GRACE,
    SETTINGS_POLL_EVERY,
    SLOW_UPDATE_INTERVAL,
    TIMEOUT,
    UPDATE_INTERVAL,
    host_unique_id,
    is_display,
)

_LOGGER = logging.getLogger(__name__)

type ViewSonicConfigEntry = ConfigEntry[ViewSonicCoordinator]


def create_coordinator(
    hass: HomeAssistant, entry: ViewSonicConfigEntry
) -> ViewSonicCoordinator:
    if is_display(entry.data.get(CONF_MODEL)):
        return DisplayCoordinator(hass, entry)
    return ProjectorCoordinator(hass, entry)


class ViewSonicCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Shared state and power/volume/mute/source handling."""

    config_entry: ViewSonicConfigEntry

    platforms: ClassVar[list[Platform]]
    default_model: str
    power_grace: int
    volume_max: int
    device_class: MediaPlayerDeviceClass | None = None
    icon_on: str
    icon_off: str
    # Exceptions raised by the protocol client when the device doesn't answer
    errors: tuple[type[Exception], ...]

    def __init__(self, hass: HomeAssistant, entry: ViewSonicConfigEntry) -> None:
        self.host: str = entry.data[CONF_HOST]
        self.device_name: str = entry.data.get(CONF_NAME, DEFAULT_NAME)
        self.model: str = entry.data.get(CONF_MODEL, self.default_model)
        self.mac: str | None = entry.data.get(CONF_MAC)
        self.reduce_traffic: bool = entry.data.get(CONF_REDUCE_TRAFFIC, False)
        self.unique_id = host_unique_id(self.host)
        self.sw_version: str | None = None
        self.serial: str | None = None

        self._cycle = 0
        self._power_override: bool | None = None
        self._power_override_until = 0.0

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"ViewSonic {self.host}",
            update_interval=timedelta(
                seconds=SLOW_UPDATE_INTERVAL if self.reduce_traffic else UPDATE_INTERVAL
            ),
        )

    @property
    def device_info(self) -> DeviceInfo:
        info = DeviceInfo(
            identifiers={(DOMAIN, self.unique_id)},
            name=self.device_name,
            manufacturer="ViewSonic",
            model=self.model,
            connections={(DOMAIN, self.host)},
        )
        if self.mac:
            info["connections"].add((dr.CONNECTION_NETWORK_MAC, self.mac))
        if self.sw_version:
            info["sw_version"] = self.sw_version
        if self.serial:
            info["serial_number"] = self.serial
        return info

    @property
    def is_on(self) -> bool:
        """The device is on and can be controlled."""
        return bool(self.data and self.data["reachable"] and self.data["on"])

    @property
    def volume_level(self) -> float | None:
        volume = self.data["volume"]
        return (
            None if volume is None else min(volume, self.volume_max) / self.volume_max
        )

    @property
    @abstractmethod
    def source_list(self) -> list[str]:
        """Names of the sources that can be selected."""

    @property
    def extra_attributes(self) -> dict[str, Any]:
        """Extra state attributes of the media player."""
        return {}

    # Polling

    async def _async_update_data(self) -> dict[str, Any]:
        previous = self.data or {
            "reachable": False,
            "on": False,
            "power": False,
            "volume": None,
            "mute": None,
            "source": None,
            "signal": None,
            "settings": {},
        }
        data = {**previous, "settings": dict(previous["settings"])}

        try:
            data["on"] = await self._async_poll(data, was_on=previous["on"])
            data["reachable"] = True
            if not previous["reachable"]:
                _LOGGER.debug("%s is reachable, on=%s", self.host, data["on"])
        except self.errors as err:
            # Displays (and projectors without "Standby LAN Control") close their
            # control port in standby, so this is expected while the device is off
            if previous["reachable"]:
                _LOGGER.debug("%s is not responding (standby?): %s", self.host, err)
            data["reachable"] = False
            data["on"] = False

        data["power"] = self._power_state(data["on"])
        return data

    @abstractmethod
    async def _async_poll(self, data: dict[str, Any], was_on: bool) -> bool:
        """Poll the device, update ``data`` and return whether it is on."""

    def _power_state(self, on: bool) -> bool:
        """Power state to show, which stays as requested until the device follows."""
        if self._power_override is None or time.time() >= self._power_override_until:
            self._power_override = None
            return on
        if self._power_override == on:
            self._power_override = None
        return on if self._power_override is None else self._power_override

    def update_data(self, **changes: Any) -> None:
        """Store optimistic state after a command and notify the entities."""
        self.data.update(changes)
        self.async_update_listeners()

    # Commands

    def _ensure_on(self) -> None:
        if not self.is_on:
            # Fail fast instead of running into a timeout
            raise HomeAssistantError(
                f"{self.device_name} is off or still starting up. Turn it on first."
            )

    async def _async_command(self, description: str, command: Awaitable) -> None:
        """Run a protocol command, raising a HomeAssistantError if it fails."""
        try:
            ok = await command
        except self.errors as err:
            raise HomeAssistantError(
                f"Unable to {description} on {self.device_name}: {err}"
            ) from err
        if ok is False:
            raise HomeAssistantError(f"{self.device_name} rejected {description}")

    async def async_turn_on(self) -> None:
        await self._async_turn_on()
        self._set_power_override(True)

    async def async_turn_off(self) -> None:
        await self._async_turn_off()
        self._set_power_override(False)

    async def async_toggle_power(self) -> None:
        if self.data["power"]:
            await self.async_turn_off()
        else:
            await self.async_turn_on()

    def _set_power_override(self, on: bool) -> None:
        self._power_override = on
        self._power_override_until = time.time() + self.power_grace
        self.update_data(power=on)

    async def async_set_volume_level(self, level: float) -> None:
        self._ensure_on()
        volume = max(0, min(self.volume_max, round(level * self.volume_max)))
        await self._async_set_volume(volume)
        self.update_data(volume=volume)

    async def async_volume_step(self, up: bool) -> None:
        self._ensure_on()
        await self._async_volume_step(up)
        if (volume := self.data["volume"]) is not None:
            volume = volume + 1 if up else volume - 1
            self.update_data(volume=max(0, min(self.volume_max, volume)))

    async def async_set_mute(self, mute: bool) -> None:
        self._ensure_on()
        await self._async_set_mute(mute)
        self.update_data(mute=mute)

    async def async_toggle_mute(self) -> None:
        await self.async_set_mute(not self.data["mute"])

    async def async_select_source(self, source: str) -> None:
        self._ensure_on()
        if source not in self.source_list:
            raise HomeAssistantError(f"Unknown source {source}")
        await self._async_select_source(source)
        self.update_data(source=source)

    @abstractmethod
    async def _async_turn_on(self) -> None: ...

    @abstractmethod
    async def _async_turn_off(self) -> None: ...

    @abstractmethod
    async def _async_set_volume(self, volume: int) -> None: ...

    @abstractmethod
    async def _async_volume_step(self, up: bool) -> None: ...

    @abstractmethod
    async def _async_set_mute(self, mute: bool) -> None: ...

    @abstractmethod
    async def _async_select_source(self, source: str) -> None: ...

    @abstractmethod
    async def async_close(self) -> None:
        """Close the connection to the device."""

    async def async_shutdown(self) -> None:
        await super().async_shutdown()
        await self.async_close()


class ProjectorCoordinator(ViewSonicCoordinator):
    """Projector using the RS-232/LAN Control Protocol V1.5 (TCP 4661)."""

    platforms: ClassVar[list[Platform]] = [
        Platform.MEDIA_PLAYER,
        Platform.BINARY_SENSOR,
    ]
    default_model = DEFAULT_PROJECTOR_MODEL
    power_grace = PROJECTOR_POWER_GRACE
    volume_max = projector.VOLUME_MAX
    icon_on = "mdi:projector"
    icon_off = "mdi:projector-off"
    errors = (projector.ProjectorError,)

    def __init__(self, hass: HomeAssistant, entry: ViewSonicConfigEntry) -> None:
        super().__init__(hass, entry)
        self.client = projector.ProjectorClient(
            self.host,
            timeout=TIMEOUT,
            command_gap=2.0 if self.reduce_traffic else 0.2,
        )

    @property
    def source_list(self) -> list[str]:
        return PROJECTOR_MODELS.get(self.model, PROJECTOR_MODELS[self.default_model])

    async def _async_poll(self, data: dict[str, Any], was_on: bool) -> bool:
        power = await self.client.read(projector.READ_POWER)
        if power is None:
            # Not available right now, keep the previous state
            return was_on
        on = power in (projector.POWER_ON, projector.POWER_WARMING)
        if not on:
            return False

        # When reducing traffic only one of the values is polled per update
        self._cycle += 1
        step = self._cycle % 3 if self.reduce_traffic else None
        if step in (None, 0):
            data["volume"] = await self.client.read(projector.READ_VOLUME)
        if step in (None, 1):
            mute = await self.client.read(projector.READ_MUTE)
            data["mute"] = None if mute is None else mute == 1
        if step in (None, 2):
            source = await self.client.read(projector.READ_SOURCE)
            data["source"] = None
            if source is not None:
                data["source"] = projector.SOURCE_NAMES.get(source)
                if data["source"] is None:
                    _LOGGER.warning("%s reported unknown source %s", self.host, source)
        return True

    async def _async_turn_on(self) -> None:
        await self._async_command(
            "turn on", self.client.write(projector.WRITE_POWER_ON)
        )

    async def _async_turn_off(self) -> None:
        await self._async_command(
            "turn off", self.client.write(projector.WRITE_POWER_OFF)
        )

    async def _async_set_volume(self, volume: int) -> None:
        await self._async_command(
            "set volume", self.client.write(projector.WRITE_VOLUME, volume)
        )

    async def _async_volume_step(self, up: bool) -> None:
        command = projector.WRITE_VOLUME_UP if up else projector.WRITE_VOLUME_DOWN
        await self._async_command("change volume", self.client.write(command))

    async def _async_set_mute(self, mute: bool) -> None:
        await self._async_command(
            "mute", self.client.write(projector.WRITE_MUTE, int(mute))
        )

    async def _async_select_source(self, source: str) -> None:
        await self._async_command(
            "select source",
            self.client.write(projector.WRITE_SOURCE, projector.SOURCES[source]),
        )

    async def async_close(self) -> None:
        await self.client.close()


# Display settings that can be read back: key -> (get command, command type)
DISPLAY_POLLED_SETTINGS = {
    "brightness": ("b", "g"),
    "contrast": ("a", "g"),
    "color": ("d", "g"),
    "tint": ("e", "g"),
    "backlight_level": ("B", "a"),
    "backlight": ("h", "g"),
    "freeze": ("i", "g"),
    "remote_control": ("n", "g"),
    "power_lock": ("o", "g"),
    "button_lock": ("p", "g"),
    "menu_lock": ("q", "g"),
    "temperature": ("0", "g"),
    "operating_hours": ("1", "g"),
}


class DisplayCoordinator(ViewSonicCoordinator):
    """Commercial display (CDE/LFD series) using the LFD protocol (TCP 5000)."""

    platforms: ClassVar[list[Platform]] = [
        Platform.MEDIA_PLAYER,
        Platform.BINARY_SENSOR,
        Platform.NUMBER,
        Platform.SWITCH,
        Platform.SELECT,
        Platform.SENSOR,
        Platform.BUTTON,
        Platform.REMOTE,
    ]
    default_model = DEFAULT_DISPLAY_MODEL
    power_grace = DISPLAY_POWER_GRACE
    volume_max = lfd.VOLUME_MAX
    device_class = MediaPlayerDeviceClass.TV
    icon_on = "mdi:television"
    icon_off = "mdi:television-off"
    errors = (lfd.LFDError,)

    def __init__(self, hass: HomeAssistant, entry: ViewSonicConfigEntry) -> None:
        super().__init__(hass, entry)
        self.client = lfd.LFDClient(self.host, timeout=TIMEOUT)
        # Labels the user gave the inputs on the display: {input code: label}
        self.input_labels: dict[str, str] = {}
        self.input_codes: list[str] = list(
            DISPLAY_MODELS.get(self.model, DISPLAY_MODELS[self.default_model])
        )
        self._info_loaded = False

    @staticmethod
    def _input_name(code: str) -> str:
        return lfd.INPUTS.get(code, code)

    @property
    def source_list(self) -> list[str]:
        return [self._input_name(code) for code in self.input_codes]

    @property
    def extra_attributes(self) -> dict[str, Any]:
        return {
            "signal_detected": self.data["signal"],
            "input_labels": {
                self._input_name(code): label
                for code, label in self.input_labels.items()
            },
        }

    async def _async_poll(self, data: dict[str, Any], was_on: bool) -> bool:
        if not self._info_loaded:
            await self._async_load_info()

        if await self.client.get(lfd.GET_POWER) != lfd.ON:
            return False

        volume = await self.client.get(lfd.GET_VOLUME)
        data["volume"] = int(volume) if volume and volume.isdigit() else None

        mute = await self.client.get(lfd.GET_MUTE)
        data["mute"] = mute == lfd.ON if mute in (lfd.OFF, lfd.ON) else None

        source = await self.client.get(lfd.GET_INPUT)
        if source and len(source) == 3:
            # 1st digit is signal detection, the remaining two digits are the input code
            data["signal"] = source[0] == "1"
            data["source"] = self._input_name("0" + source[1:].upper())

        self._cycle += 1
        if not was_on or self.reduce_traffic or self._cycle % SETTINGS_POLL_EVERY == 0:
            for key, (command, cmd_type) in DISPLAY_POLLED_SETTINGS.items():
                data["settings"][key] = await self.client.get(
                    command, cmd_type=cmd_type
                )
        return True

    async def _async_load_info(self) -> None:
        if inputs := await self.client.get_inputs():
            self.input_labels = inputs
            self.input_codes = list(inputs)

        mac = lfd.format_mac(await self.client.get(lfd.GET_MAC))
        if mac and mac != self.mac:
            self.mac = mac
            # Persist the MAC so Wake-on-LAN works after a restart while the display is off
            self.hass.config_entries.async_update_entry(
                self.config_entry, data={**self.config_entry.data, CONF_MAC: mac}
            )

        self.sw_version = await self.client.get(lfd.GET_FIRMWARE)
        self.serial = await self.client.get(lfd.GET_SERIAL)
        self._info_loaded = True

        dev_reg = dr.async_get(self.hass)
        if device := dev_reg.async_get_device(identifiers={(DOMAIN, self.unique_id)}):
            dev_reg.async_update_device(
                device.id, sw_version=self.sw_version, serial_number=self.serial
            )

    async def async_send(self, command: str, value: str, cmd_type: str = "s") -> None:
        """Send a set command, raising a HomeAssistantError if it fails."""
        self._ensure_on()
        await self._async_command(
            f"send command {cmd_type}{command}{value}",
            self.client.set(command, value, cmd_type),
        )

    async def async_set_setting(
        self, key: str, command: str, value: str, cmd_type: str = "s"
    ) -> None:
        """Send a set command and store the new value of a polled setting."""
        await self.async_send(command, value, cmd_type)
        self.data["settings"][key] = value
        self.async_update_listeners()

    async def _async_turn_on(self) -> None:
        if self.mac:
            try:
                await self.hass.async_add_executor_job(
                    lfd.send_wake_on_lan, self.mac, lfd.wake_on_lan_targets(self.host)
                )
            except (OSError, ValueError) as err:
                _LOGGER.warning("Failed to send Wake-on-LAN to %s: %s", self.mac, err)
        elif not self.client.connected:
            _LOGGER.warning(
                "MAC address of display %s is unknown, so it can't be woken from "
                "standby. It is learned automatically the next time the display is on",
                self.host,
            )
        try:
            await self.client.set(lfd.SET_POWER, lfd.ON)
        except lfd.LFDError as err:
            # In standby the control port is closed; Wake-on-LAN does the job there
            if not self.mac:
                raise HomeAssistantError(
                    f"Unable to turn on {self.device_name}: {err}"
                ) from err

    async def _async_turn_off(self) -> None:
        if self.is_on:
            await self.async_send(lfd.SET_POWER, lfd.OFF)

    async def _async_set_volume(self, volume: int) -> None:
        await self.async_send(lfd.SET_VOLUME, f"{volume:03d}")

    async def _async_volume_step(self, up: bool) -> None:
        await self.async_send(lfd.SET_VOLUME, lfd.VOLUME_UP if up else lfd.VOLUME_DOWN)

    async def _async_set_mute(self, mute: bool) -> None:
        await self.async_send(lfd.SET_MUTE, lfd.ON if mute else lfd.OFF)

    async def _async_select_source(self, source: str) -> None:
        code = next(
            code for code in self.input_codes if self._input_name(code) == source
        )
        await self.async_send(lfd.SET_INPUT, code)

    async def async_close(self) -> None:
        await self.client.close()
