"""DataUpdateCoordinator that periodically pushes values to PVOutput."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_API_KEY,
    CONF_DRY_RUN,
    CONF_ENTITY_ENERGY_TOTAL,
    CONF_ENTITY_POWER,
    CONF_ENTITY_STATUS,
    CONF_ENTITY_TEMPERATURE,
    CONF_ENTITY_VOLTAGE,
    CONF_INCLUDE_TEMPERATURE,
    CONF_INCLUDE_VOLTAGE,
    CONF_INTERVAL,
    CONF_SKIP_STATUSES,
    CONF_SYSTEM_ID,
    DEFAULT_DRY_RUN,
    DEFAULT_INCLUDE_TEMPERATURE,
    DEFAULT_INCLUDE_VOLTAGE,
    DEFAULT_INTERVAL,
    DEFAULT_SKIP_STATUSES,
    DOMAIN,
    PVOUTPUT_TIMEOUT,
    PVOUTPUT_URL,
    STATE_DRY_RUN,
    STATE_OK,
    STATE_SKIPPED,
)
from .helpers import status_label_from_state, to_celsius, to_watthours, to_watts

_LOGGER = logging.getLogger(__name__)


class PVOutputUpdateFailed(UpdateFailed):
    """Raised when a value could not be read or the PVOutput upload failed."""


class SolarEdge2PVOutputCoordinator(DataUpdateCoordinator[dict]):
    """Reads configured HA entities and uploads them to PVOutput."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL)
            ),
        )

    def _skip_statuses(self) -> set[str]:
        raw = self.entry.options.get(CONF_SKIP_STATUSES, DEFAULT_SKIP_STATUSES)
        return {s.strip().lower() for s in raw.split(",") if s.strip()}

    def _get_numeric_state(self, entity_id: str, *, required: bool) -> tuple[float | None, str | None]:
        state: State | None = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            msg = f"Entity {entity_id} is unavailable/unknown"
            if required:
                raise PVOutputUpdateFailed(msg)
            _LOGGER.debug(msg)
            return None, None
        try:
            value = float(state.state)
        except (TypeError, ValueError) as exc:
            msg = f"Entity {entity_id} did not return a numeric value: {state.state!r}"
            if required:
                raise PVOutputUpdateFailed(msg) from exc
            _LOGGER.warning(msg)
            return None, None
        unit = state.attributes.get("unit_of_measurement")
        return value, unit

    def _get_status_label(self, entity_id: str) -> str | None:
        state: State | None = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            _LOGGER.debug("Status entity %s is unavailable/unknown, uploading without status", entity_id)
            return None
        return status_label_from_state(state.state)

    async def _async_update_data(self) -> dict:
        data = self.entry.data
        options = self.entry.options

        power_w = None
        if data.get(CONF_ENTITY_POWER):
            value, unit = self._get_numeric_state(data[CONF_ENTITY_POWER], required=False)
            if value is not None:
                power_w = to_watts(value, unit)

        energy_value, energy_unit = self._get_numeric_state(
            data[CONF_ENTITY_ENERGY_TOTAL], required=True
        )
        energy_wh = to_watthours(energy_value, energy_unit)

        temperature_c = None
        if options.get(CONF_INCLUDE_TEMPERATURE, DEFAULT_INCLUDE_TEMPERATURE) and data.get(
            CONF_ENTITY_TEMPERATURE
        ):
            value, unit = self._get_numeric_state(data[CONF_ENTITY_TEMPERATURE], required=False)
            if value is not None:
                temperature_c = to_celsius(value, unit)

        voltage_v = None
        if options.get(CONF_INCLUDE_VOLTAGE, DEFAULT_INCLUDE_VOLTAGE) and data.get(
            CONF_ENTITY_VOLTAGE
        ):
            value, _unit = self._get_numeric_state(data[CONF_ENTITY_VOLTAGE], required=False)
            if value is not None:
                voltage_v = value

        status_label = None
        if data.get(CONF_ENTITY_STATUS):
            status_label = self._get_status_label(data[CONF_ENTITY_STATUS])

        if status_label and status_label.strip().lower() in self._skip_statuses():
            _LOGGER.info("Status=%s - skipping PVOutput upload (see skip_statuses option)", status_label)
            return {
                "state": STATE_SKIPPED,
                "status_label": status_label,
                "power_w": power_w,
                "energy_wh": energy_wh,
                "last_update": dt_util.now(),
                "message": f"Skipped (status={status_label})",
            }

        if power_w is not None and power_w < 0:
            power_w = 0

        now = dt_util.now()
        payload = {
            "d": now.strftime("%Y%m%d"),
            "t": now.strftime("%H:%M"),
            "v1": str(int(round(energy_wh))),
            "c1": "1",
        }
        if power_w is not None:
            payload["v2"] = str(int(round(power_w)))
        if temperature_c is not None:
            payload["v5"] = str(round(temperature_c, 1))
        if voltage_v:
            payload["v6"] = str(round(voltage_v, 1))

        if options.get(CONF_DRY_RUN, DEFAULT_DRY_RUN):
            _LOGGER.info("dry_run active - would send to PVOutput: %s", payload)
            return {
                "state": STATE_DRY_RUN,
                "status_label": status_label,
                "power_w": power_w,
                "energy_wh": energy_wh,
                "last_update": now,
                "message": "Dry run - not sent",
            }

        await self._upload(payload)

        return {
            "state": STATE_OK,
            "status_label": status_label,
            "power_w": power_w,
            "energy_wh": energy_wh,
            "last_update": now,
            "message": "Upload successful",
        }

    async def _upload(self, payload: dict) -> None:
        data = self.entry.data
        session = async_get_clientsession(self.hass)
        headers = {
            "X-Pvoutput-Apikey": data[CONF_API_KEY],
            "X-Pvoutput-SystemId": data[CONF_SYSTEM_ID],
        }
        try:
            async with asyncio.timeout(PVOUTPUT_TIMEOUT):
                resp = await session.post(PVOUTPUT_URL, headers=headers, data=payload)
                text = await resp.text()
        except (asyncio.TimeoutError, TimeoutError) as exc:
            raise PVOutputUpdateFailed(f"PVOutput request timed out: {exc}") from exc
        except Exception as exc:  # aiohttp.ClientError and friends
            raise PVOutputUpdateFailed(f"Connection to PVOutput failed: {exc}") from exc

        if resp.status != 200:
            raise PVOutputUpdateFailed(f"PVOutput responded with HTTP {resp.status}: {text.strip()}")
        _LOGGER.debug("PVOutput OK: %s", text.strip())
