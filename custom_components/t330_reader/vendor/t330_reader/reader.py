import logging
import time
from typing import Any

import serial

from . import mbus

LOG = logging.getLogger("t330_reader")

PREAMBLE_ZERO_COUNT = 240
COMMAND_TIMEOUT_S = 1.5
POST_SWITCH_SETTLE_S = 0.2

SEQ1_RETRIES_AFTER_FIRST = 10
SEQ2_RETRIES_AFTER_FIRST = 5
SEQ3_RETRIES_AFTER_FIRST = 2

SEQ_READ_VERSION = bytes([0x68, 0x05, 0x05, 0x68, 0x73, 0xFE, 0x51, 0x0F, 0x0F, 0xE0, 0x16])
SEQ_APP_RESET = bytes([0x68, 0x04, 0x04, 0x68, 0x53, 0xFE, 0x50, 0x00, 0xA1, 0x16])
SEQ_REQ_78 = bytes([0x68, 0x07, 0x07, 0x68, 0x73, 0xFE, 0x51, 0x0F, 0x70, 0x00, 0x01, 0x42, 0x16])
SEQ_SWITCH_9600 = bytes([0x10, 0x7C, 0xFE, 0x7A, 0x16])
SEQ3_CONFIRM = bytes([0x68, 0x05, 0x05, 0x68, 0x08, 0x00, 0x78, 0x0F, 0x00, 0x8F, 0x16])


def open_serial(port: str, baudrate: int) -> serial.Serial:
    return serial.Serial(
        port=port,
        baudrate=baudrate,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_EVEN,
        stopbits=serial.STOPBITS_ONE,
        timeout=0.1,
    )


def send_command(ser: serial.Serial, frame: bytes) -> None:
    ser.write(b"\x00" * PREAMBLE_ZERO_COUNT)
    ser.write(frame)
    ser.flush()
    LOG.debug("TX: %s", frame.hex(" "))


def read_exact(ser: serial.Serial, length: int, timeout_s: float) -> bytes | None:
    deadline = time.monotonic() + timeout_s
    data = bytearray()

    while len(data) < length:
        chunk = ser.read(length - len(data))
        if chunk:
            data.extend(chunk)
            continue
        if time.monotonic() >= deadline:
            return None
    return bytes(data)


def read_packet(ser: serial.Serial, timeout_s: float = COMMAND_TIMEOUT_S) -> bytes | None:
    deadline = time.monotonic() + timeout_s

    while time.monotonic() < deadline:
        first = ser.read(1)
        if not first:
            continue

        b0 = first[0]

        if b0 == 0x00:
            continue

        if b0 == 0xE5:
            packet = first
            LOG.debug("RX ACK: %s", packet.hex(" "))
            return packet

        if b0 == 0x10:
            rest = read_exact(ser, 4, timeout_s)
            packet = first + rest if rest else None
            if packet:
                LOG.debug("RX short: %s", packet.hex(" "))
            return packet

        if b0 == 0x68:
            header_rest = read_exact(ser, 3, timeout_s)
            if not header_rest:
                return None

            l1, l2, marker = header_rest
            if l1 != l2 or marker != 0x68:
                continue

            body_tail = read_exact(ser, l1 + 2, timeout_s)
            if not body_tail:
                return None

            packet = first + header_rest + body_tail
            LOG.debug("RX long: %s", packet.hex(" "))
            return packet

    return None


def is_seq3_confirmation(packet: bytes) -> bool:
    return packet == SEQ3_CONFIRM


def send_and_wait_packet(
    ser: serial.Serial,
    frame: bytes,
    retries_after_first: int,
    label: str,
) -> bytes:
    attempts = 1 + retries_after_first
    for attempt in range(1, attempts + 1):
        send_command(ser, frame)
        packet = read_packet(ser, timeout_s=COMMAND_TIMEOUT_S)
        LOG.debug(
            "%s attempt %d/%d -> %s",
            label,
            attempt,
            attempts,
            packet.hex(" ") if packet else "<timeout>",
        )
        if mbus.is_valid_packet(packet):
            assert packet is not None
            return packet
    raise RuntimeError(f"No valid response for {label}")


def collect_long_frames(
    ser: serial.Serial,
    max_frames: int = 12,
    timeout_s: float = 8.0,
) -> list[bytes]:
    frames: list[bytes] = []
    deadline = time.monotonic() + timeout_s

    while time.monotonic() < deadline and len(frames) < max_frames:
        packet = read_packet(ser, timeout_s=1.5)
        if packet and mbus.is_valid_long_frame(packet):
            frames.append(packet)

    return frames


def read_meter(port: str, frame_count: int = 12) -> dict[str, Any]:
    with open_serial(port, 2400) as ser:
        ser.reset_input_buffer()

        version_packet = send_and_wait_packet(
            ser, SEQ_READ_VERSION, SEQ1_RETRIES_AFTER_FIRST, "READ_VERSION"
        )
        version_string = mbus.extract_ascii_version(version_packet)

        send_and_wait_packet(ser, SEQ_APP_RESET, SEQ2_RETRIES_AFTER_FIRST, "APP_RESET")

        seq3_packet = send_and_wait_packet(ser, SEQ_REQ_78, SEQ3_RETRIES_AFTER_FIRST, "REQ_78")
        if not is_seq3_confirmation(seq3_packet):
            raise RuntimeError(
                f"REQ_78 did not return expected confirmation: {seq3_packet.hex(' ')}"
            )

        send_command(ser, SEQ_SWITCH_9600)
        time.sleep(POST_SWITCH_SETTLE_S)
        ser.baudrate = 9600
        time.sleep(POST_SWITCH_SETTLE_S)

        frames = collect_long_frames(ser, max_frames=frame_count, timeout_s=8.0)
        if not frames:
            raise RuntimeError("No long frames received after switching to 9600 baud")

    header = mbus.parse_fixed_data_header(frames[0])
    all_records = []
    for frame in frames:
        payload = mbus.extract_variable_data(frame)
        all_records.extend(mbus.parse_records(payload))

    result = mbus.normalize_records(all_records)
    result["version_string"] = version_string
    result["frame_count"] = len(frames)
    result["header"] = {
        "ci": f"0x{header.ci:02X}",
        "id_bcd_hex": header.identification_number_bcd,
        "manufacturer_hex": header.manufacturer_hex,
        "version": header.version,
        "medium": header.medium,
        "access_number": header.access_number,
        "status": header.status,
        "signature_hex": header.signature_hex,
    }
    return result
