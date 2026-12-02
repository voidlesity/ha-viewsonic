"""Media player (power, volume, mute and source) for ViewSonic devices."""

from __future__ import annotations

from typing import Any

from homeassistant.components.media_player import (  # type: ignore
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant  # type: ignore
from homeassistant.helpers.entity_platform import AddEntitiesCallback  # type: ignore

from .coordinator import ViewSonicConfigEntry
from .entity import ViewSonicEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ViewSonicConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([ViewSonicMediaPlayer(entry.runtime_data)])


class ViewSonicMediaPlayer(ViewSonicEntity, MediaPlayerEntity):
    """The device itself; named after the device."""

    _attr_name = None
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.SELECT_SOURCE
    )

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_class = coordinator.device_class

    @property
    def state(self) -> MediaPlayerState:
        return (
            MediaPlayerState.ON
            if self.coordinator.data["power"]
            else MediaPlayerState.OFF
        )

    @property
    def icon(self) -> str:
        if self.coordinator.data["power"]:
            return self.coordinator.icon_on
        return self.coordinator.icon_off

    @property
    def volume_level(self) -> float | None:
        return self.coordinator.volume_level

    @property
    def is_volume_muted(self) -> bool | None:
        return self.coordinator.data["mute"]

    @property
    def source(self) -> str | None:
        return self.coordinator.data["source"]

    @property
    def source_list(self) -> list[str]:
        return self.coordinator.source_list

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.coordinator.extra_attributes

    async def async_turn_on(self) -> None:
        await self.coordinator.async_turn_on()

    async def async_turn_off(self) -> None:
        await self.coordinator.async_turn_off()

    async def async_set_volume_level(self, volume: float) -> None:
        await self.coordinator.async_set_volume_level(volume)

    async def async_volume_up(self) -> None:
        await self.coordinator.async_volume_step(up=True)

    async def async_volume_down(self) -> None:
        await self.coordinator.async_volume_step(up=False)

    async def async_mute_volume(self, mute: bool) -> None:
        await self.coordinator.async_set_mute(mute)

    async def async_select_source(self, source: str) -> None:
        await self.coordinator.async_select_source(source)
