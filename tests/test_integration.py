"""Tests against a real (test-mode) Home Assistant core."""
from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.solaredge2pvoutput.const import DOMAIN
from custom_components.solaredge2pvoutput.helpers import status_label_from_state
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

UPLOAD = "custom_components.solaredge2pvoutput.coordinator.SolarEdge2PVOutputCoordinator._upload"
DATA = {
    "entity_energy_total": "sensor.energy",
    "entity_power": "sensor.power",
    "entity_temperature": "sensor.temperature",
    "api_key": "key",
    "system_id": "1",
    "name": "Dach",
}


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    yield


@pytest.fixture
def upload():
    with patch(UPLOAD, new=AsyncMock()) as mock:
        yield mock


@pytest.fixture
async def entry(hass, upload):
    hass.states.async_set("sensor.energy", "1234.5", {"unit_of_measurement": "kWh"})
    hass.states.async_set("sensor.power", "2.5", {"unit_of_measurement": "kW"})
    hass.states.async_set("sensor.temperature", "0.0", {"unit_of_measurement": "°C"})
    entry = MockConfigEntry(domain=DOMAIN, data=DATA, unique_id=f"{DOMAIN}_1", title="Dach")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_payload_including_zero_degrees(hass, entry, upload):
    payload = upload.call_args.args[0]
    assert (payload["v1"], payload["v2"], payload["v5"]) == ("1234500", "2500", "0.0")


async def test_reconfigure_updates_unique_id_and_reloads_once(hass, entry, upload, caplog):
    upload.reset_mock()
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"entity_energy_total": "sensor.energy"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"api_key": "key", "system_id": "2"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.unique_id == f"{DOMAIN}_2"
    assert entry.title == "PVOutput 2"
    assert upload.call_count == 1
    assert "update listener" not in caplog.text


async def test_uploads_continue_with_disabled_status_sensor(hass, entry, upload):
    registry = er.async_get(hass)
    entity = er.async_entries_for_config_entry(registry, entry.entry_id)[0]
    registry.async_update_entity(entity.entity_id, disabled_by=er.RegistryEntryDisabler.USER)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    upload.reset_mock()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=305))
    await hass.async_block_till_done()
    assert upload.call_count == 1


def test_status_labels():
    assert status_label_from_state("2") == status_label_from_state("2.0") == "Sleeping"
    assert status_label_from_state("Producing") == "Producing"
    assert status_label_from_state("99") == "unknown (99)"
