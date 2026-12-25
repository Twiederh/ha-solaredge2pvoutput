"""Config flow for the SolarEdge to PVOutput integration."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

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
    CONF_NAME,
    CONF_SKIP_STATUSES,
    CONF_SYSTEM_ID,
    DEFAULT_DRY_RUN,
    DEFAULT_INCLUDE_TEMPERATURE,
    DEFAULT_INCLUDE_VOLTAGE,
    DEFAULT_INTERVAL,
    DEFAULT_SKIP_STATUSES,
    DOMAIN,
    MIN_INTERVAL,
)

OPTIONAL_ENTITY_KEYS = (
    CONF_ENTITY_POWER,
    CONF_ENTITY_TEMPERATURE,
    CONF_ENTITY_VOLTAGE,
    CONF_ENTITY_STATUS,
)


def _entity_selector(domain: str = "sensor") -> selector.EntitySelector:
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=domain))


class SolarEdge2PVOutputConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow: pick source entities, then PVOutput credentials.

    Can be run multiple times (Settings -> Devices & Services -> Add
    Integration -> "SolarEdge to PVOutput" again) to map several inverters,
    each with its own set of entities, 1:1 to their own PVOutput System ID.

    An existing entry can also be edited later via its "Reconfigure" menu
    entry (Settings -> Devices & Services -> SolarEdge to PVOutput -> 3-dot
    menu -> Reconfigure) - this re-runs the same two steps, pre-filled with
    the current values, so entities can be added/changed/removed without
    deleting and re-adding the integration.
    """

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None):
        self._data = dict(self._get_reconfigure_entry().data)
        return await self.async_step_user()

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            self._data[CONF_ENTITY_ENERGY_TOTAL] = user_input[CONF_ENTITY_ENERGY_TOTAL]
            # Explicitly write back every optional entity, incl. a cleared
            # (now-missing/None) one - so reconfiguring can both add an
            # entity (e.g. voltage) and remove one, not just add.
            for key in OPTIONAL_ENTITY_KEYS:
                self._data[key] = user_input.get(key)
            return await self.async_step_pvoutput()

        schema = vol.Schema(
            {
                vol.Required(CONF_ENTITY_ENERGY_TOTAL): _entity_selector(),
                vol.Optional(CONF_ENTITY_POWER): _entity_selector(),
                vol.Optional(CONF_ENTITY_TEMPERATURE): _entity_selector(),
                vol.Optional(CONF_ENTITY_VOLTAGE): _entity_selector(),
                vol.Optional(CONF_ENTITY_STATUS): _entity_selector(),
            }
        )
        schema = self.add_suggested_values_to_schema(schema, self._data)
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_pvoutput(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        reconfigure_entry = (
            self._get_reconfigure_entry() if self.source == SOURCE_RECONFIGURE else None
        )

        if user_input is not None:
            self._data.update({CONF_NAME: user_input.get(CONF_NAME), **user_input})
            title = self._data.get(CONF_NAME) or f"PVOutput {self._data[CONF_SYSTEM_ID]}"

            await self.async_set_unique_id(f"{DOMAIN}_{self._data[CONF_SYSTEM_ID]}")
            # Only enforce "already configured" if this would actually collide
            # with a *different* entry - reconfiguring without changing the
            # System ID must not abort against itself.
            if (
                reconfigure_entry is None
                or self._data[CONF_SYSTEM_ID] != reconfigure_entry.data.get(CONF_SYSTEM_ID)
            ):
                self._abort_if_unique_id_configured()

            if reconfigure_entry is not None:
                # The entry's update listener (see __init__.py) reloads it.
                # async_update_reload_and_abort would reload a second time
                # and is refused for entries with a listener from Home
                # Assistant 2026.12 on.
                self.hass.config_entries.async_update_entry(
                    reconfigure_entry, unique_id=self.unique_id, title=title, data=self._data
                )
                return self.async_abort(reason="reconfigure_successful")

            return self.async_create_entry(
                title=title,
                data=self._data,
                options={
                    CONF_INTERVAL: DEFAULT_INTERVAL,
                    CONF_INCLUDE_TEMPERATURE: DEFAULT_INCLUDE_TEMPERATURE,
                    CONF_INCLUDE_VOLTAGE: DEFAULT_INCLUDE_VOLTAGE,
                    CONF_SKIP_STATUSES: DEFAULT_SKIP_STATUSES,
                    CONF_DRY_RUN: DEFAULT_DRY_RUN,
                },
            )

        schema = vol.Schema(
            {
                vol.Optional(CONF_NAME): str,
                vol.Required(CONF_API_KEY): str,
                vol.Required(CONF_SYSTEM_ID): str,
            }
        )
        schema = self.add_suggested_values_to_schema(schema, self._data)
        return self.async_show_form(step_id="pvoutput", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return SolarEdge2PVOutputOptionsFlow()


class SolarEdge2PVOutputOptionsFlow(OptionsFlow):
    """Options: interval, which optional values to include, skip statuses, dry run."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_INTERVAL, default=options.get(CONF_INTERVAL, DEFAULT_INTERVAL)
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=MIN_INTERVAL, max=3600, step=10, mode=selector.NumberSelectorMode.BOX
                    )
                ),
                vol.Required(
                    CONF_INCLUDE_TEMPERATURE,
                    default=options.get(CONF_INCLUDE_TEMPERATURE, DEFAULT_INCLUDE_TEMPERATURE),
                ): selector.BooleanSelector(),
                vol.Required(
                    CONF_INCLUDE_VOLTAGE,
                    default=options.get(CONF_INCLUDE_VOLTAGE, DEFAULT_INCLUDE_VOLTAGE),
                ): selector.BooleanSelector(),
                vol.Required(
                    CONF_SKIP_STATUSES,
                    default=options.get(CONF_SKIP_STATUSES, DEFAULT_SKIP_STATUSES),
                ): str,
                vol.Required(
                    CONF_DRY_RUN, default=options.get(CONF_DRY_RUN, DEFAULT_DRY_RUN)
                ): selector.BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
