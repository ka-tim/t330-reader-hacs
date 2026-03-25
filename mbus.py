import math
from collections.abc import Iterable
from typing import Any

from .types import FixedDataHeader, MBusRecord


def is_valid_short_frame(packet: bytes) -> bool:
    return (
        len(packet) == 5
        and packet[0] == 0x10
        and packet[-1] == 0x16
        and ((packet[1] + packet[2]) & 0xFF) == packet[3]
    )


def is_valid_long_frame(packet: bytes) -> bool:
    if len(packet) < 6 or packet[0] != 0x68:
        return False
    if packet[1] != packet[2] or packet[3] != 0x68:
        return False
    expected_size = packet[1] + 6
    if len(packet) != expected_size:
        return False
    checksum = sum(packet[4 : 4 + packet[1]]) & 0xFF
    return checksum == packet[4 + packet[1]] and packet[-1] == 0x16


def is_valid_packet(packet: bytes | None) -> bool:
    if not packet:
        return False
    if packet == b"\xe5":
        return True
    if packet[0] == 0x10:
        return is_valid_short_frame(packet)
    if packet[0] == 0x68:
        return is_valid_long_frame(packet)
    return False


def extract_ascii_version(packet: bytes) -> str | None:
    if not is_valid_long_frame(packet):
        return None
    data = packet[7:-2]
    best = ""
    current: list[str] = []

    for b in data:
        if 32 <= b <= 126:
            current.append(chr(b))
        else:
            candidate = "".join(current)
            if len(candidate) > len(best):
                best = candidate
            current = []

    candidate = "".join(current)
    if len(candidate) > len(best):
        best = candidate
    return best or None


def parse_fixed_data_header(long_frame: bytes) -> FixedDataHeader:
    if not is_valid_long_frame(long_frame):
        raise ValueError("Invalid long frame")

    if long_frame[6] != 0x72:
        raise ValueError(f"Unsupported CI for fixed header parsing: 0x{long_frame[6]:02X}")

    header = long_frame[7:19]
    return FixedDataHeader(
        ci=long_frame[6],
        identification_number_bcd=header[0:4].hex(),
        manufacturer_hex=header[4:6].hex(),
        version=header[6],
        medium=header[7],
        access_number=header[8],
        status=header[9],
        signature_hex=header[10:12].hex(),
    )


def extract_variable_data(long_frame: bytes) -> bytes:
    if not is_valid_long_frame(long_frame):
        return b""
    ci = long_frame[6]
    if ci == 0x72:
        return long_frame[19:-2]
    return long_frame[7:-2]


def decode_bcd_le(data: bytes) -> int:
    digits: list[str] = []
    for byte in data:
        lo = byte & 0x0F
        hi = (byte >> 4) & 0x0F
        digits.append(str(lo))
        digits.append(str(hi))
    value_str = "".join(reversed(digits)).lstrip("0")
    return int(value_str or "0")


def decode_int_le(data: bytes, signed: bool = False) -> int:
    return int.from_bytes(data, "little", signed=signed)


def decode_datetime_f(data: bytes) -> str | None:
    if len(data) < 4:
        return None

    minute = data[0] & 0x3F
    hour = data[1] & 0x1F
    day = data[2] & 0x1F
    month = data[3] & 0x0F
    year = 2000 + ((data[2] >> 5) | ((data[3] >> 4) << 3))

    if not (0 <= minute <= 59 and 0 <= hour <= 23 and 1 <= day <= 31 and 1 <= month <= 12):
        return None

    return f"{year:04d}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}"


def data_length_from_dif(data_field: int) -> int | None:
    mapping = {
        0x00: 0,
        0x01: 1,
        0x02: 2,
        0x03: 3,
        0x04: 4,
        0x06: 6,
        0x07: 8,
        0x09: 1,
        0x0A: 2,
        0x0B: 3,
        0x0C: 4,
        0x0E: 6,
        0x0F: None,
    }
    return mapping.get(data_field)


def vif_info(vif: int) -> tuple[str | None, float | None, str | None]:
    if 0x00 <= vif <= 0x07:
        return "energy", 10 ** ((vif & 0x07) - 3), "Wh"
    if 0x10 <= vif <= 0x17:
        return "volume", 10 ** ((vif & 0x07) - 6), "m3"
    if 0x28 <= vif <= 0x2F:
        return "power", 10 ** ((vif & 0x07) - 3), "W"
    if 0x38 <= vif <= 0x3F:
        return "flow_rate", 10 ** ((vif & 0x07) - 6), "m3/h"
    if 0x58 <= vif <= 0x5B:
        return "flow_temperature", 10 ** ((vif & 0x03) - 3), "°C"
    if 0x5C <= vif <= 0x5F:
        return "return_temperature", 10 ** ((vif & 0x03) - 3), "°C"
    if 0x60 <= vif <= 0x63:
        return "temperature_difference", 10 ** ((vif & 0x03) - 3), "K"
    if 0x20 <= vif <= 0x23:
        return "on_time", 1.0, ["s", "min", "h", "d"][vif & 0x03]
    if 0x24 <= vif <= 0x27:
        return "operating_time", 1.0, ["s", "min", "h", "d"][vif & 0x03]
    return None, None, None


def decode_data_value(data_field: int, raw: bytes) -> Any:
    if data_field == 0x00:
        return None
    if data_field in {0x01, 0x02, 0x03, 0x04, 0x06, 0x07}:
        return decode_int_le(raw, signed=False)
    if data_field in {0x09, 0x0A, 0x0B, 0x0C, 0x0E}:
        return decode_bcd_le(raw)
    return raw.hex()


def parse_records(payload: bytes) -> list[MBusRecord]:
    records: list[MBusRecord] = []
    i = 0

    while i < len(payload):
        dif = payload[i]
        i += 1

        if dif == 0x2F:
            continue

        data_field = dif & 0x0F
        function_field = (dif >> 4) & 0x03
        storage = (dif >> 6) & 0x01
        tariff = 0
        subunit = 0

        has_dife = bool(dif & 0x80)
        dife_idx = 0
        while has_dife:
            if i >= len(payload) or dife_idx > 10:
                break
            dife = payload[i]
            i += 1
            has_dife = bool(dife & 0x80)
            subunit += ((dife >> 6) & 0x01) << dife_idx
            tariff += ((dife >> 4) & 0x03) << (dife_idx * 2)
            storage += (dife & 0x0F) << (1 + dife_idx * 4)
            dife_idx += 1

        if i >= len(payload):
            break

        vif_raw = payload[i]
        i += 1
        vif = vif_raw & 0x7F

        vifes: list[int] = []
        has_vife = bool(vif_raw & 0x80)
        while has_vife:
            if i >= len(payload):
                break
            vife = payload[i]
            i += 1
            vifes.append(vife & 0x7F)
            has_vife = bool(vife & 0x80)

        length = data_length_from_dif(data_field)
        if length is None or i + length > len(payload):
            break

        raw_data = payload[i : i + length]
        i += length

        value = decode_data_value(data_field, raw_data)
        label, factor, unit = vif_info(vif)

        if isinstance(value, int) and factor is not None:
            value = value * factor

        if vif == 0x6D and len(raw_data) >= 4:
            label = "datetime"
            unit = None
            value = decode_datetime_f(raw_data)

        records.append(
            MBusRecord(
                dif=dif,
                vif=vif,
                vifes=vifes,
                storage=storage,
                tariff=tariff,
                subunit=subunit,
                function_field=function_field,
                raw_data=raw_data,
                value=value,
                unit=unit,
                label=label,
            )
        )

    return records


def _candidate_score(rec: MBusRecord) -> tuple[int, int, int, int]:
    is_storage0 = 1 if rec.storage == 0 else 0
    is_tariff0 = 1 if rec.tariff == 0 else 0
    is_subunit0 = 1 if rec.subunit == 0 else 0
    is_instantaneous = 1 if rec.function_field == 0 else 0
    return (is_storage0, is_tariff0, is_subunit0, is_instantaneous)


def choose_best(records: Iterable[MBusRecord], label: str) -> MBusRecord | None:
    candidates = [r for r in records if r.label == label]
    if not candidates:
        return None
    candidates.sort(key=_candidate_score, reverse=True)
    return candidates[0]


def normalize_records(records: list[MBusRecord]) -> dict[str, Any]:
    result: dict[str, Any] = {
        "records": [r.as_public_dict() for r in records],
    }

    for label in (
        "energy",
        "volume",
        "power",
        "flow_rate",
        "flow_temperature",
        "return_temperature",
        "temperature_difference",
        "on_time",
        "operating_time",
        "datetime",
    ):
        rec = choose_best(records, label)
        if rec is not None:
            result[label] = {"value": rec.value, "unit": rec.unit}

    ft = result.get("flow_temperature", {}).get("value")
    rt = result.get("return_temperature", {}).get("value")
    if isinstance(ft, (int, float)) and isinstance(rt, (int, float)):
        result["temperature_difference_calculated"] = {
            "value": round(ft - rt, 3),
            "unit": "K",
        }

        td = result.get("temperature_difference", {}).get("value")
        if not isinstance(td, (int, float)) or not math.isfinite(float(td)) or abs(float(td)) > 100:
            result["temperature_difference"] = result["temperature_difference_calculated"]

    return result
