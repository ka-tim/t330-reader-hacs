from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy, UnitOfPower, UnitOfTemperature, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import T330ReaderCoordinator


@dataclass(frozen=True, slots=True)
class _T330Field:
    key: str
    name: str
    unit: str | None = None


FIELDS: list[_T330Field] = [
    _T330Field("energy", "Energy", UnitOfEnergy.WATT_HOUR),
    _T330Field("volume", "Volume", UnitOfVolume.CUBIC_METERS),
    _T330Field("power", "Power", UnitOfPower.WATT),
    _T330Field("flow_temperature", "Flow temperature", UnitOfTemperature.CELSIUS),
    _T330Field("return_temperature", "Return temperature", UnitOfTemperature.CELSIUS),
    _T330Field("temperature_difference", "Temperature difference", UnitOfTemperature.CELSIUS),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = T330ReaderCoordinator(hass, entry.data)
    await coordinator.async_config_entry_first_refresh()

    entities: list[T330ReaderSensor] = [
        T330ReaderSensor(coordinator, SensorEntityDescription(key=f.key, name=f.name), f.unit)
        for f in FIELDS
    ]
    async_add_entities(entities)


class T330ReaderSensor(CoordinatorEntity[T330ReaderCoordinator], SensorEntity):
    def __init__(
        self,
        coordinator: T330ReaderCoordinator,
        description: SensorEntityDescription,
        unit: str | None,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_{description.key}"
        self._attr_native_unit_of_measurement = unit

    @property
    def native_value(self):
        data = self.coordinator.data or {}
        field = data.get(self.entity_description.key)
        if isinstance(field, dict):
            return field.get("value")
        return None

