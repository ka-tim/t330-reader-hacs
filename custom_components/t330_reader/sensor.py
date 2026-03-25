from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import T330ReaderCoordinator


@dataclass(frozen=True, slots=True)
class _T330Field:
    key: str
    name: str
    native_unit: str | None = None
    value_factor: float = 1.0
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None


FIELDS: list[_T330Field] = [
    # The T330 reports "energy" in Wh. For Home Assistant's Energy Dashboard we expose it
    # as "Gas" in kWh (unit conversion + device/state class).
    _T330Field(
        key="energy",
        name="Gas",
        native_unit="kWh",
        value_factor=0.001,
        device_class=SensorDeviceClass.GAS,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    _T330Field(key="volume", name="Volume", native_unit="m3"),
    _T330Field(key="power", name="Power", native_unit="W"),
    _T330Field(key="flow_temperature", name="Flow temperature", native_unit="°C"),
    _T330Field(key="return_temperature", name="Return temperature", native_unit="°C"),
    _T330Field(key="temperature_difference", name="Temperature difference", native_unit="°C"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = T330ReaderCoordinator(hass, entry.data)
    await coordinator.async_config_entry_first_refresh()

    entities: list[T330ReaderSensor] = [
        T330ReaderSensor(
            coordinator,
            SensorEntityDescription(
                key=f.key,
                name=f.name,
                device_class=f.device_class,
                state_class=f.state_class,
            ),
            native_unit=f.native_unit,
            value_factor=f.value_factor,
        )
        for f in FIELDS
    ]
    async_add_entities(entities)


class T330ReaderSensor(CoordinatorEntity[T330ReaderCoordinator], SensorEntity):
    def __init__(
        self,
        coordinator: T330ReaderCoordinator,
        description: SensorEntityDescription,
        native_unit: str | None,
        value_factor: float,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_{description.key}"
        self._attr_native_unit_of_measurement = native_unit
        self._value_factor = value_factor

    @property
    def native_value(self):
        data = self.coordinator.data or {}
        field = data.get(self.entity_description.key)
        if isinstance(field, dict):
            value = field.get("value")
            if isinstance(value, (int, float)):
                return value * self._value_factor
            return None
        return None

