from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, TypedDict, cast

from .reader import read_meter as _read_meter


class MeterHeader(TypedDict):
    ci: str
    id_bcd_hex: str
    manufacturer_hex: str
    version: int
    medium: int
    access_number: int
    status: int
    signature_hex: str


class MeterValue(TypedDict):
    value: Any
    unit: str | None


class MeterReadResult(TypedDict, total=False):
    version_string: str | None
    frame_count: int
    header: MeterHeader

    energy: MeterValue
    volume: MeterValue
    power: MeterValue
    flow_rate: MeterValue
    flow_temperature: MeterValue
    return_temperature: MeterValue
    temperature_difference: MeterValue
    temperature_difference_calculated: MeterValue
    on_time: MeterValue
    operating_time: MeterValue
    datetime: MeterValue

    records: list[dict[str, Any]]


@dataclass(frozen=True, slots=True)
class ReadOptions:
    """Public options for meter reads."""

    frame_count: int = 12


def read_meter(port: str, *, options: ReadOptions | None = None) -> MeterReadResult:
    """Read a T330 meter from a serial port.

    This is the stable, public synchronous API.
    """

    opts = options or ReadOptions()
    return cast(MeterReadResult, _read_meter(port, frame_count=opts.frame_count))


async def async_read_meter(port: str, *, options: ReadOptions | None = None) -> MeterReadResult:
    """Async wrapper suitable for event-loop based integrations.

    Runs the synchronous reader in a thread via asyncio.to_thread().
    """

    opts = options or ReadOptions()
    return await asyncio.to_thread(read_meter, port, options=opts)
