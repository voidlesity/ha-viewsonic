"""Binary sensors (connection, signal) for ViewSonic devices."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (  # type: ignore
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory  # type: ignore
from homeassistant.core import HomeAssistant  # type: ignore
from homeassistant.helpers.entity_platform import AddEntitiesCallback  # type: ignore

from .coordinator import DisplayCoordinator, ViewSonicConfigEntry
from .entity import DisplayEntity, ViewSonicEntity

CONNECTION = BinarySensorEntityDescription(
    key="connection",
    name="Connection",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
    entity_category=EntityCategory.DIAGNOSTIC,
)

SIGNAL = BinarySensorEntityDescription(
    key="signal",
    name="Signal detected",
    icon="mdi:video-input-hdmi",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ViewSonicConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = [ConnectionSensor(coordinator, CONNECTION)]
    if isinstance(coordinator, DisplayCoordinator):
        entities.append(SignalSensor(coordinator, SIGNAL))
    async_add_entities(entities)


class ConnectionSensor(ViewSonicEntity, BinarySensorEntity):
    """Whether the device's control port is reachable (often closed in standby)."""

    @property
    def is_on(self) -> bool:
        return self.coordinator.data["reachable"]


class SignalSensor(DisplayEntity, BinarySensorEntity):
    """Whether the current input of a display has a video signal."""

    @property
    def is_on(self) -> bool | None:
        if not self.coordinator.is_on:
            return False
        return self.coordinator.data["signal"]
