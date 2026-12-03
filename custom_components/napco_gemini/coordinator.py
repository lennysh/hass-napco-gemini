"""Connection manager + polling coordinator for the Napco keypad gateway.

The iSee gateway accepts a single connection at a time, so every operation
(poll or command) goes through one asyncio lock: connect -> op -> close. This
keeps the socket free between operations so the iBridge app can still connect.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DEFAULT_SCAN_INTERVAL, DOMAIN
from .napco_keypad import NapcoKeypad, PanelState

_LOGGER = logging.getLogger(__name__)


class NapcoCoordinator(DataUpdateCoordinator[PanelState]):
    """Polls panel status and serializes all gateway access."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, host: str, port: int,
                 keypad_model: str = 'RP1CAe'):
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.entry = entry
        self._host = host
        self._port = port
        self._keypad_model = keypad_model
        self._lock = asyncio.Lock()

    async def _async_update_data(self) -> PanelState:
        try:
            return await self._run(lambda kp: kp.get_status())
        except OSError as err:
            raise UpdateFailed(f"error talking to {self._host}:{self._port}: {err}") from err

    async def _run(self, fn):
        """Acquire the single session, run fn(keypad) in the executor, close."""
        async with self._lock:
            return await self.hass.async_add_executor_job(self._blocking, fn)

    def _blocking(self, fn):
        kp = NapcoKeypad(self._host, self._port, keypad_model=self._keypad_model)
        try:
            kp.connect()
            return fn(kp)
        finally:
            kp.close()

    # command helpers (used by the entity) ---------------------------------
    async def _command(self, action):
        """Run a control action, then read fresh status on the same connection
        and publish it immediately (fast UI feedback, no extra reconnect)."""
        def fn(kp):
            action(kp)
            time.sleep(0.4)  # let the panel update its LCD before we read
            return kp.get_status(settle=2.0)
        state = await self._run(fn)
        self.async_set_updated_data(state)

    async def async_arm_stay(self):
        await self._command(lambda kp: kp.arm_stay())

    async def async_arm_away(self):
        await self._command(lambda kp: kp.arm_away())

    async def async_arm_night(self):
        await self._command(lambda kp: kp.arm_night())

    async def async_disarm(self, code: str):
        await self._command(lambda kp: kp.disarm(code))

    async def async_send_keys(self, keys):
        await self._command(lambda kp: kp.send_keys(keys))
