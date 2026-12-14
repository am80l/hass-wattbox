"""Sensor platform for wattbox."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from datetime import timedelta
from inspect import signature
from typing import Any

from homeassistant.components.integration.sensor import IntegrationSensor
from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME, CONF_RESOURCES, STATE_UNKNOWN, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.util import slugify

from .const import DOMAIN, DOMAIN_DATA, SENSOR_TYPES
from .entity import WattBoxEntity

_LOGGER = logging.getLogger(__name__)

# Core 2025.10 needs hass, 2026.10 takes neither, and 2026.11 needs device_class.
_INTEGRAL_PARAMETERS = signature(IntegrationSensor.__init__).parameters


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up WattBox sensors from a config entry."""
    async_add_entities(
        _build_sensors(
            hass, entry.data[CONF_NAME], entry.data.get(CONF_RESOURCES, SENSOR_TYPES)
        )
    )


async def async_setup_platform(
    hass: HomeAssistant,
    _config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType,
) -> None:
    """Set up WattBox sensors from YAML discovery."""
    async_add_entities(
        _build_sensors(hass, discovery_info[CONF_NAME], discovery_info[CONF_RESOURCES])
    )


def _build_sensors(
    hass: HomeAssistant, name: str, resources: Iterable[str]
) -> list[WattBoxSensor | WattBoxIntegrationSensor]:
    """Keep direct measurements available if Core changes the derived sensor API."""
    entities: list[WattBoxSensor | WattBoxIntegrationSensor] = [
        WattBoxSensor(hass, name, sensor_type)
        for resource in resources
        if (sensor_type := resource.lower()) in SENSOR_TYPES
    ]
    # Preserve the historical energy unique ID even when the power ID changed.
    clean_name = name.replace(" ", "_").lower()
    serial = hass.data[DOMAIN_DATA][name].serial_number
    source = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{serial}-sensor-power_value"
    )
    if source is None:
        # On first setup Core has not registered this batch of sensors yet.
        source = f"sensor.{slugify(f'{name} Power')}"
    try:
        energy = WattBoxIntegrationSensor(
            hass=hass,
            name=name,
            integration_method="trapezoidal",
            sensor_name=f"{name} Total Energy",
            round_digits=2,
            source_entity=source,
            unique_id=f"{clean_name}_total_energy",
            unit_prefix="k",
            unit_time=UnitOfTime.HOURS,
            max_sub_interval=timedelta(minutes=5),
        )
    except TypeError:
        _LOGGER.exception(
            "Could not construct %s Total Energy, keeping direct measurements", name
        )
    else:
        entities.append(energy)
    return entities


class WattBoxSensor(WattBoxEntity, SensorEntity):
    """WattBox Sensor class."""

    def __init__(self, hass: HomeAssistant, name: str, sensor_type: str) -> None:
        super().__init__(hass, name, sensor_type)
        self.sensor_type: str = sensor_type
        self._attr_name = f"{name} {SENSOR_TYPES[self.sensor_type]['name']}"
        self._attr_native_unit_of_measurement = SENSOR_TYPES[self.sensor_type]["unit"]
        self._attr_icon = SENSOR_TYPES[self.sensor_type]["icon"]
        self._attr_unique_id = f"{self._wattbox.serial_number}-sensor-{sensor_type}"

    async def async_update(self) -> None:
        """Update the sensor."""
        # Check the data and update the value.
        self._attr_native_value = getattr(
            self._wattbox, self.sensor_type, STATE_UNKNOWN
        )


class WattBoxIntegrationSensor(IntegrationSensor):
    """WattBox Integration Sensor that includes device info."""

    def __init__(
        self,
        hass: HomeAssistant,
        name: str,
        integration_method: str,
        sensor_name: str,
        source_entity: str,
        unique_id: str,
        unit_prefix: str,
        unit_time: UnitOfTime,
        round_digits: int = 2,
        max_sub_interval: timedelta | None = None,
    ) -> None:
        # Use a default max_sub_interval if none provided
        if max_sub_interval is None:
            max_sub_interval = timedelta(minutes=5)

        # Pass only keywords supported by this Core. None keeps class inference.
        compat: dict[str, Any] = {}
        if "hass" in _INTEGRAL_PARAMETERS:
            compat["hass"] = hass
        if "device_class" in _INTEGRAL_PARAMETERS:
            compat["device_class"] = None

        super().__init__(
            integration_method=integration_method,
            name=sensor_name,
            round_digits=round_digits,
            source_entity=source_entity,
            unique_id=unique_id,
            unit_prefix=unit_prefix,
            unit_time=unit_time,
            max_sub_interval=max_sub_interval,
            **compat,
        )

        # Get the WattBox instance to create device info
        self._wattbox = hass.data[DOMAIN_DATA][name]

        # Set device info manually
        from getmac import get_mac_address  # type: ignore[import-not-found]
        from homeassistant.helpers import device_registry as dr
        from homeassistant.helpers.entity import DeviceInfo

        device_info = DeviceInfo(
            identifiers={(DOMAIN, self._wattbox.serial_number)},
            name=name,
            manufacturer="WattBox",
            model=getattr(self._wattbox, "hardware_version", None) or "WattBox",
            sw_version=getattr(self._wattbox, "firmware_version", None),
            serial_number=self._wattbox.serial_number,
            configuration_url=(
                f"http://{self._wattbox.host}:{self._wattbox.port}"
                if hasattr(self._wattbox, "host") and hasattr(self._wattbox, "port")
                else None
            ),
        )

        # Add MAC address connection if host is available
        if hasattr(self._wattbox, "host") and self._wattbox.host:
            try:
                mac_address = get_mac_address(ip=self._wattbox.host)
                if mac_address:
                    device_info["connections"] = {
                        (dr.CONNECTION_NETWORK_MAC, mac_address)
                    }
            except Exception:
                pass  # MAC address lookup is optional

        self._attr_device_info = device_info
