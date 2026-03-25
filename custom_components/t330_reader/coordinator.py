from __future__ import annotations

from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_PORT, CONF_SCAN_INTERVAL, DOMAIN
from .vendor.t330_reader.api import ReadOptions, async_read_meter


class T330ReaderCoordinator(DataUpdateCoordinator[dict]):
    def __init__(self, hass: HomeAssistant, config: dict) -> None:
        self._port: str = config[CONF_PORT]
        scan_interval_s: int = int(config[CONF_SCAN_INTERVAL])

        super().__init__(
            hass,
            logger=__import__("logging").getLogger(__name__),
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval_s),
        )

    async def _async_update_data(self) -> dict:
        try:
            return await async_read_meter(self._port, options=ReadOptions())
        except Exception as exc:  # noqa: BLE001
            raise UpdateFailed(str(exc)) from exc

