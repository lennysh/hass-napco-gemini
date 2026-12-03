"""Alarm control panel entity for Napco Gemini."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity,
    AlarmControlPanelEntityFeature,
    AlarmControlPanelState,
    CodeFormat,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import NapcoCoordinator

# PanelState (library) -> HA alarm state
_STATE_MAP = {
    ("disarmed", None): AlarmControlPanelState.DISARMED,
    ("arming", None): AlarmControlPanelState.ARMING,
    ("armed", "stay"): AlarmControlPanelState.ARMED_HOME,
    ("armed", "away"): AlarmControlPanelState.ARMED_AWAY,
    ("armed", "night"): AlarmControlPanelState.ARMED_NIGHT,
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: NapcoCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([NapcoAlarmPanel(coordinator, entry)])

    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        "send_keys",
        {vol.Required("keys"): vol.Any(cv.string, [cv.string])},
        "async_send_keys",
    )


class NapcoAlarmPanel(CoordinatorEntity[NapcoCoordinator], AlarmControlPanelEntity):
    """Represents the panel as an HA alarm control panel."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_code_arm_required = False  # Napco arms (hold Stay/Away) without a code
    _attr_code_format = CodeFormat.NUMBER  # show numeric keypad for disarm
    _attr_supported_features = (
        AlarmControlPanelEntityFeature.ARM_HOME
        | AlarmControlPanelEntityFeature.ARM_AWAY
        | AlarmControlPanelEntityFeature.ARM_NIGHT
    )

    def __init__(self, coordinator: NapcoCoordinator, entry: ConfigEntry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.unique_id or entry.entry_id}_alarm"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Napco Gemini",
            manufacturer="Napco",
            model="Gemini (iSee keypad)",
        )

    @property
    def alarm_state(self) -> AlarmControlPanelState | None:
        st = self.coordinator.data
        if st is None:
            return None
        if st.state == "arming":
            return AlarmControlPanelState.ARMING
        return _STATE_MAP.get((st.state, st.mode))

    @property
    def extra_state_attributes(self) -> dict:
        st = self.coordinator.data
        if st is None:
            return {}
        return {
            "lcd": st.lcd,
            "ready": st.ready,
            "mode": st.mode,
            "exit_delay_s": st.exit_delay_s,
        }

    async def async_alarm_disarm(self, code: str | None = None) -> None:
        if not code:
            raise ValueError("a user code is required to disarm")
        await self.coordinator.async_disarm(code)

    async def async_alarm_arm_home(self, code: str | None = None) -> None:
        await self.coordinator.async_arm_stay()

    async def async_alarm_arm_away(self, code: str | None = None) -> None:
        await self.coordinator.async_arm_away()

    async def async_alarm_arm_night(self, code: str | None = None) -> None:
        await self.coordinator.async_arm_night()

    async def async_send_keys(self, keys) -> None:
        """Send a raw keypad sequence. `keys` may be a list, or a string:
        a digit-run like "1234" -> individual digits; otherwise split on
        commas/spaces. Tokens: digits, names (STAY, ENTER, ...), or 0xNN."""
        import re
        if isinstance(keys, str):
            keys = list(keys) if keys.isdigit() else re.split(r"[,\s]+", keys.strip())
        keys = [k for k in keys if k != ""]
        await self.coordinator.async_send_keys(keys)
