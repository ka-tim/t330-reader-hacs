"""CLI entry-point for t330_reader."""

import argparse
import json
import logging

from .api import ReadOptions, read_meter

LOG = logging.getLogger("t330_reader")


def main() -> int:
    parser = argparse.ArgumentParser(description="Landis+Gyr Ultraheat T330 reader")
    parser.add_argument("port", help="Serial port, e.g. /dev/ttyUSB0")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    parser.add_argument(
        "--frame-count", type=int, default=12, help="Maximum number of long frames to collect"
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    try:
        result = read_meter(args.port, options=ReadOptions(frame_count=args.frame_count))
    except Exception as exc:
        LOG.error("%s", exc)
        return 1

    if args.pretty:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(json.dumps(result, ensure_ascii=False))

    return 0
