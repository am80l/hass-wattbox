"""Exercise both WattBox setup paths against Core's real integral sensor."""

import unittest
from datetime import timedelta
from decimal import Decimal
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.components.sensor import SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.wattbox import sensor
from custom_components.wattbox.const import DOMAIN_DATA, SENSOR_TYPES


class SensorSetupTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        config_dir = TemporaryDirectory()
        self.addCleanup(config_dir.cleanup)
        self.hass = HomeAssistant(config_dir.name)
        self.addAsyncCleanup(self.hass.async_stop, force=True)
        self.registry = self.enterContext(patch.object(er, "async_get")).return_value
        self.registry.async_get_entity_id.return_value = None
        self.registry.async_get.return_value = None
        self.registry.entities.get_entry.return_value = None
        self.hass.data[DOMAIN_DATA] = {
            "Test Rack": SimpleNamespace(serial_number="test-serial", power_value=150)
        }

    async def setup_sensors(self, yaml):
        entities = []
        if yaml:
            await sensor.async_setup_platform(
                self.hass,
                {},
                entities.extend,
                {"name": "Test Rack", "resources": [*SENSOR_TYPES, "has_ups"]},
            )
        else:
            entry = SimpleNamespace(data={"name": "Test Rack"})
            await sensor.async_setup_entry(self.hass, entry, entities.extend)
        return entities

    async def test_yaml_and_config_entry_preserve_sensors_and_total(self):
        for yaml in (True, False):
            with self.subTest(yaml=yaml):
                entities = await self.setup_sensors(yaml)
                self.assertEqual(len(entities), 7)
                *measurements, energy = entities
                self.assertEqual(
                    {s.unique_id for s in measurements},
                    {f"test-serial-sensor-{resource}" for resource in SENSOR_TYPES},
                )
                power = next(s for s in measurements if s.sensor_type == "power_value")
                await power.async_update()
                self.assertEqual(power.native_value, 150)
                self.assertEqual(power.native_unit_of_measurement, "W")
                self.assertEqual(energy.name, "Test Rack Total Energy")
                self.assertEqual(energy.unique_id, "test_rack_total_energy")
                self.assertEqual(
                    energy.extra_state_attributes["source"], "sensor.test_rack_power"
                )
                self.assertEqual(energy.device_info, power.device_info)
                self.assertEqual(energy.state_class, SensorStateClass.TOTAL)
                self.assertEqual(energy._max_sub_interval, timedelta(minutes=5))

    async def test_renamed_source_and_new_hyphenated_name_keep_energy_id(self):
        name = "WattBox-HTTP"
        self.hass.data[DOMAIN_DATA][name] = self.hass.data[DOMAIN_DATA]["Test Rack"]
        for registered in (None, "sensor.renamed_power"):
            with self.subTest(registered=registered):
                self.registry.async_get_entity_id.return_value = registered
                entities = []
                await sensor.async_setup_platform(
                    self.hass,
                    {},
                    entities.extend,
                    {"name": name, "resources": ["power_value"]},
                )
                power, energy = entities
                self.registry.async_get_entity_id.assert_called_with(
                    "sensor", "wattbox", power.unique_id
                )
                self.assertEqual(energy.unique_id, "wattbox-http_total_energy")
                self.assertEqual(
                    energy.extra_state_attributes["source"],
                    registered or "sensor.wattbox_http_power",
                )

    async def test_restore_total_and_derive_kwh_from_watts(self):
        *_, energy = await self.setup_sensors(yaml=True)
        energy.hass = self.hass
        energy.entity_id = "sensor.test_rack_total_energy"
        self.hass.states.async_set(
            "sensor.test_rack_power", "150", {"unit_of_measurement": "W"}
        )
        previous = SimpleNamespace(
            native_value=Decimal("123.456"),
            last_valid_state=Decimal("123.456"),
            native_unit_of_measurement=None,
        )
        with patch.object(
            energy, "async_get_last_sensor_data", AsyncMock(return_value=previous)
        ):
            await energy.async_added_to_hass()
        self.assertEqual(energy.native_value, Decimal("123.46"))
        self.assertEqual(energy.native_unit_of_measurement, "kWh")
        self.assertIsNone(energy.device_class)

    async def test_incompatible_integral_does_not_hide_measurements(self):
        for yaml in (True, False):
            with (
                self.subTest(yaml=yaml),
                patch.object(
                    sensor,
                    "WattBoxIntegrationSensor",
                    side_effect=TypeError("new Core argument"),
                ),
                self.assertLogs(sensor.__name__, level="ERROR") as logs,
            ):
                entities = await self.setup_sensors(yaml)
                self.assertEqual({s.sensor_type for s in entities}, set(SENSOR_TYPES))
                self.assertIn("Total Energy", logs.output[0])
