from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class FixedDataHeader:
    ci: int
    identification_number_bcd: str
    manufacturer_hex: str
    version: int
    medium: int
    access_number: int
    status: int
    signature_hex: str


@dataclass(slots=True)
class MBusRecord:
    dif: int
    vif: int
    vifes: list[int]
    storage: int
    tariff: int
    subunit: int
    function_field: int
    raw_data: bytes
    value: Any
    unit: str | None
    label: str | None

    def as_public_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "value": self.value,
            "unit": self.unit,
            "storage": self.storage,
            "tariff": self.tariff,
            "subunit": self.subunit,
            "function_field": self.function_field,
            "dif": f"0x{self.dif:02X}",
            "vif": f"0x{self.vif:02X}",
            "vifes": [f"0x{x:02X}" for x in self.vifes],
            "raw_data": self.raw_data.hex(),
        }
