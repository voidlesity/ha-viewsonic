"""Diagnostic sensors for ViewSonic commercial displays."""

from __future__ import annotations

from homeassistant.components.sensor import (  # type: ignore
    RestoreSensor,
    SensorDeviceClass,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (  # type: ignore
    EntityCategory,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant  # type: ignore
from homeassistant.helpers.entity_platform import AddEntitiesCallback  # type: ignore

from .coordinator import ViewSonicConfigEntry
from .entity import DisplayEntity

# The state is polled as the setting with the same key
SENSORS = [
    SensorEntityDescription(
        key="temperature",
        name="Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="operating_hours",
        name="Operating hours",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfTime.HOURS,
        icon="mdi:timer-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ViewSonicConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        DisplaySensor(entry.runtime_data, description) for description in SENSORS
    )


class DisplaySensor(DisplayEntity, RestoreSensor):
    """A polled value; the last known value is kept while the display is off."""

    def __init__(self, coordinator, description: SensorEntityDescription) -> None:
        super().__init__(coordinator, description)
        self._restored_value = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if last := await self.async_get_last_sensor_data():
            self._restored_value = last.native_value

    @property
    def native_value(self):
        value = self.settings.get(self.entity_description.key)
        if value is not None:
            try:
                return int(value)
            except ValueError:
                pass
        return self._restored_value
