"""Diagnostic sensor showing the state of the last PVOutput upload."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_SYSTEM_ID, DOMAIN
from .coordinator import SolarEdge2PVOutputCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: SolarEdge2PVOutputCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([PVOutputUploadStatusSensor(coordinator, entry)])


class PVOutputUploadStatusSensor(CoordinatorEntity[SolarEdge2PVOutputCoordinator], SensorEntity):
    """State reflects the outcome of the most recent upload attempt."""

    _attr_has_entity_name = True
    _attr_translation_key = "upload_status"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:upload-network"

    def __init__(self, coordinator: SolarEdge2PVOutputCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_upload_status"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="solaredge2pvoutput",
            model=f"PVOutput System {entry.data.get(CONF_SYSTEM_ID)}",
            configuration_url="https://pvoutput.org",
        )

    @property
    def native_value(self) -> str | None:
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get("state")

    @property
    def extra_state_attributes(self) -> dict:
        if not self.coordinator.data:
            return {}
        data = self.coordinator.data
        return {
            "status_label": data.get("status_label"),
            "power_w": data.get("power_w"),
            "energy_wh": data.get("energy_wh"),
            "last_update": data.get("last_update").isoformat() if data.get("last_update") else None,
            "message": data.get("message"),
        }
