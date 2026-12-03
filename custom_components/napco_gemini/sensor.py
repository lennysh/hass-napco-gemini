"""Sensor entities for Napco Gemini (keypad LCD text)."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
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
    async_add_entities([NapcoDisplaySensor(coordinator, entry)])


class NapcoDisplaySensor(CoordinatorEntity[NapcoCoordinator], SensorEntity):
    """The keypad LCD display text."""

    _attr_has_entity_name = True
    _attr_name = "Display"
    _attr_icon = "mdi:alarm-panel"

    def __init__(self, coordinator: NapcoCoordinator, entry: ConfigEntry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.unique_id or entry.entry_id}_display"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def native_value(self) -> str | None:
        st = self.coordinator.data
        if st is None or not st.lcd:
            return None
        return " / ".join(st.lcd)

    @property
    def extra_state_attributes(self) -> dict:
        st = self.coordinator.data
        if st is None:
            return {}
        return {
            "lines": st.lcd,
            "panel_state": st.state,
            "mode": st.mode,
            "ready": st.ready,
            "exit_delay_s": st.exit_delay_s,
        }
