"""The list of weather cameras, read twice a day.

It holds the address of every picture. MeteoSwiss writes the list anew each
night, so a changed address or a camera that is gone is noticed here. The
pictures themselves are not polled: a camera reads its picture when somebody
looks at it.
"""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Picture, Station, WebcamError, async_fetch_directory, describe_error
from .const import CONF_STATIONS, DIRECTORY_INTERVAL, DOMAIN, ISSUE_STATION_GONE

_LOGGER = logging.getLogger(__name__)


def station_issue(station_id: str) -> str:
    """Id of the notice for a camera that is no longer in the list."""
    return f"{ISSUE_STATION_GONE}_{station_id}"


class WeatherCameras(DataUpdateCoordinator[dict[str, Station]]):
    """The weather cameras MeteoSwiss lists at the moment."""

    config_entry: SwissWebcamsConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SwissWebcamsConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=DIRECTORY_INTERVAL)

    async def _async_update_data(self) -> dict[str, Station]:
        try:
            stations = await async_fetch_directory(async_get_clientsession(self.hass))
        except WebcamError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="list_unreachable",
                translation_placeholders={"error": describe_error(err)},
            ) from err
        for station_id in self.config_entry.data[CONF_STATIONS]:
            if station_id in stations:
                ir.async_delete_issue(self.hass, DOMAIN, station_issue(station_id))
                continue
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                station_issue(station_id),
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_STATION_GONE,
                translation_placeholders={"station": self._name(station_id)},
            )
        return stations

    def _name(self, station_id: str) -> str:
        """Name of a camera from the last list it was in, else its id."""
        station = (self.data or {}).get(station_id)
        return station.name if station else station_id


# An own camera needs no coordinator: there is one picture and nothing else.
type SwissWebcamsConfigEntry = ConfigEntry[WeatherCameras | Picture]
