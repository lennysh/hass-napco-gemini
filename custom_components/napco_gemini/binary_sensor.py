"""Binary sensor entities for Napco Gemini (ready-to-arm)."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import NapcoCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: NapcoCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([NapcoReadySensor(coordinator, entry)])


class NapcoReadySensor(CoordinatorEntity[NapcoCoordinator], BinarySensorEntity):
    """Whether the system is ready to arm (no faulted zones), when disarmed."""

    _attr_has_entity_name = True
    _attr_name = "Ready to arm"
    _attr_icon = "mdi:shield-check"

    def __init__(self, coordinator: NapcoCoordinator, entry: ConfigEntry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.unique_id or entry.entry_id}_ready"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def is_on(self) -> bool | None:
        st = self.coordinator.data
        if st is None:
            return None
        # "ready" is only meaningful while disarmed; unknown otherwise
        return st.ready
