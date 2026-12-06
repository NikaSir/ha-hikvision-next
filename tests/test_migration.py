"""Config entry migrations preserve settings and remove only legacy sensors."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import slugify
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hikvision_next import async_migrate_entry
from custom_components.hikvision_next.const import DOMAIN

from tests.conftest import TEST_CONFIG


@pytest.mark.parametrize("version", [1, 2, 3])
async def test_migrate_entry(hass: HomeAssistant, version: int) -> None:
    """Migrate v1/v2 entries with the public API and leave v3 unchanged."""
    serial_number = "Camera Serial 123"
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="My camera",
        version=version,
        minor_version=1,
        unique_id=serial_number,
        data={**TEST_CONFIG, "custom_setting": "preserved"},
        options={"custom_option": "preserved"},
    )
    entry.add_to_hass(hass)
    original_entry_id = entry.entry_id
    original_data = dict(entry.data)
    original_options = dict(entry.options)

    registry = er.async_get(hass)
    legacy_entities = [
        registry.async_get_or_create(
            "sensor",
            DOMAIN,
            f"legacy_{key}",
            suggested_object_id=f"{slugify(serial_number)}_alarm_server_{key}",
            config_entry=entry,
        )
        for key in ("protocoltype", "ipaddress", "portno", "url")
    ]
    current_entity = registry.async_get_or_create(
        "sensor", DOMAIN, "current_sensor", suggested_object_id="current_sensor", config_entry=entry
    )
    other_camera_entity = registry.async_get_or_create(
        "sensor", DOMAIN, "other_camera", suggested_object_id="other_camera_alarm_server_url"
    )

    assert await async_migrate_entry(hass, entry)

    assert entry.version == 3
    assert entry.minor_version == 1
    assert entry.entry_id == original_entry_id
    assert entry.unique_id == serial_number
    assert entry.title == "My camera"
    assert dict(entry.data) == original_data
    assert dict(entry.options) == original_options
    assert hass.config_entries.async_get_entry(original_entry_id) is entry
    assert registry.async_get(current_entity.entity_id) == current_entity
    assert registry.async_get(other_camera_entity.entity_id) == other_camera_entity
    for entity in legacy_entities:
        if version < 3:
            assert registry.async_get(entity.entity_id) is None
        else:
            assert registry.async_get(entity.entity_id) == entity


async def test_migrate_legacy_nested_unique_id(hass: HomeAssistant) -> None:
    """Preserve normalization of the format predating Core entry validation."""
    # Current Core cannot add an entry with an unhashable unique_id. Exercise
    # this historical format separately from the real ConfigEntry cases above.
    entry = SimpleNamespace(
        version=1,
        minor_version=1,
        unique_id=[["serialNumber", "Camera Serial 123"]],
        data={**TEST_CONFIG},
        options={"custom_option": "preserved"},
    )
    original_data = dict(entry.data)
    original_options = dict(entry.options)

    def update_entry(config_entry, **changes):
        for key, value in changes.items():
            setattr(config_entry, key, value)

    with patch.object(hass.config_entries, "async_update_entry", side_effect=update_entry):
        assert await async_migrate_entry(hass, entry)

    assert entry.version == 3
    assert entry.unique_id == "Camera Serial 123"
    assert entry.data == original_data
    assert entry.options == original_options
