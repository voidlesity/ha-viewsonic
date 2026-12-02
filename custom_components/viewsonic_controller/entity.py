"""Base entities for the ViewSonic Controller integration."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.entity import EntityDescription  # type: ignore
from homeassistant.helpers.update_coordinator import CoordinatorEntity  # type: ignore

from .coordinator import DisplayCoordinator, ViewSonicCoordinator


class ViewSonicEntity[CoordinatorT: ViewSonicCoordinator](
    CoordinatorEntity[CoordinatorT]
):
    """Entity of a ViewSonic device.

    Unique IDs are ``<device unique ID>_<key>``, or just the device unique ID for
    the main (media player) entity.
    """

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: CoordinatorT,
        description: EntityDescription | None = None,
    ) -> None:
        super().__init__(coordinator)
        if description is None:
            self._attr_unique_id = coordinator.unique_id
        else:
            self.entity_description = description
            self._attr_unique_id = f"{coordinator.unique_id}_{description.key}"
        self._attr_device_info = coordinator.device_info


class DisplayEntity(ViewSonicEntity[DisplayCoordinator]):
    """Entity of a commercial display."""

    @property
    def settings(self) -> dict[str, Any]:
        """Settings polled from the display (raw protocol values)."""
        return self.coordinator.data["settings"]
