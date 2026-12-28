"""One camera entity per webcam."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.components.camera import Camera
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import NotFoundError, Picture, Station, describe_error
from .const import (
    CONF_ATTRIBUTION,
    CONF_STATIONS,
    CONF_VIEW,
    DOMAIN,
    SOURCE_METEOSWISS,
    VIEW_PANORAMA,
    WEATHER_INTERVAL_S,
)
from .coordinator import SwissWebcamsConfigEntry, WeatherCameras

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 2
# Only a camera whose last request failed is asked again on its own; an
# unavailable camera is not shown, so nobody would ask for its picture.
SCAN_INTERVAL = timedelta(minutes=5)

STATION_PAGE = (
    "https://www.meteoswiss.admin.ch/services-and-publications/applications/"
    "measurement-values-and-measuring-networks.html#param=messnetz-webcams&station="
)


async def async_setup_entry(
    hass: HomeAssistant, entry: SwissWebcamsConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the cameras of an entry."""
    source = entry.runtime_data
    if not isinstance(source, WeatherCameras):
        async_add_entities([OwnCamera(entry, source)])
        return
    added: set[str] = set()

    @callback
    def add_listed() -> None:
        """Add the selected cameras; one that is missing now may come back."""
        new = [
            source.data[station_id]
            for station_id in entry.data[CONF_STATIONS]
            if station_id in source.data and station_id not in added
        ]
        added.update(station.station_id for station in new)
        async_add_entities(WeatherCamera(source, station) for station in new)

    add_listed()
    entry.async_on_unload(source.async_add_listener(add_listed))


class WebcamEntity(Camera):
    """A picture that is read when somebody looks at it."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = True
    _attr_translation_key = "webcam"

    def __init__(self, picture: Picture, view: str) -> None:
        super().__init__()
        self._picture = picture
        self._view = view
        self._failed = False
        self.content_type = picture.content_type

    @property
    def available(self) -> bool:
        """False once the picture cannot be read."""
        return not self._failed

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """How to show the picture, and when it was published."""
        taken = self._picture.taken
        return {"view": self._view, "picture_time": taken.isoformat() if taken else None}

    async def async_camera_image(self, width: int | None = None, height: int | None = None) -> bytes | None:
        """The current picture; Home Assistant scales it if a size is asked for."""
        before = (self._failed, self._picture.taken)
        content = await self._picture.async_get()
        self.content_type = self._picture.content_type
        self._note(self._picture.error)
        if before != (self._failed, self._picture.taken):
            self.async_write_ha_state()
        return None if self._failed else content

    @callback
    def _note(self, error: Exception | None) -> None:
        """Remember if the picture can be read; log a change once."""
        if error is not None and not self._failed:
            _LOGGER.warning("The picture of %s cannot be read: %s", self.entity_id, describe_error(error))
        elif error is None and self._failed:
            _LOGGER.info("The picture of %s can be read again", self.entity_id)
        self._failed = error is not None

    async def async_update(self) -> None:
        """Ask again for a picture that could not be read; free an old one."""
        if self._failed:
            await self._picture.async_get()
            self._note(self._picture.error)
        else:
            self._picture.forget_if_unseen()


class WeatherCamera(WebcamEntity):
    """A weather camera of MeteoSwiss."""

    def __init__(self, coordinator: WeatherCameras, station: Station) -> None:
        super().__init__(
            Picture(async_get_clientsession(coordinator.hass), station.url, WEATHER_INTERVAL_S), VIEW_PANORAMA
        )
        self._coordinator = coordinator
        self._station = station
        self._attr_unique_id = f"meteoswiss_{station.station_id}"
        language = coordinator.hass.config.language.split("-")[0]
        self._attr_attribution = SOURCE_METEOSWISS.get(language, SOURCE_METEOSWISS["en"])
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, station.station_id)},
            entry_type=DeviceEntryType.SERVICE,
            name=station.name,
            manufacturer="MeteoSwiss",
            configuration_url=f"{STATION_PAGE}{station.station_id}",
        )

    async def async_added_to_hass(self) -> None:
        """Follow the list of cameras."""
        await super().async_added_to_hass()
        self.async_on_remove(self._coordinator.async_add_listener(self._list_updated))

    @callback
    def _list_updated(self) -> None:
        """Take over a new address."""
        if station := self._coordinator.data.get(self._station.station_id):
            self._station = station
            self._picture.set_url(station.url)
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """False as well when MeteoSwiss no longer lists the camera."""
        return super().available and self._station.station_id in self._coordinator.data

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The place of the camera on top."""
        return {
            **super().extra_state_attributes,
            "station_id": self._station.station_id,
            "altitude": self._station.altitude,
        }

    @callback
    def _note(self, error: Exception | None) -> None:
        """An address that is gone was probably replaced: read the list again."""
        if isinstance(error, NotFoundError) and not self._failed:
            self._coordinator.config_entry.async_create_task(
                self.hass, self._coordinator.async_request_refresh(), "swiss_webcams list"
            )
        super()._note(error)


class OwnCamera(WebcamEntity):
    """A camera the user entered with the address of its picture."""

    def __init__(self, entry: SwissWebcamsConfigEntry, picture: Picture) -> None:
        super().__init__(picture, entry.data[CONF_VIEW])
        self._attr_unique_id = entry.entry_id
        self._attr_attribution = entry.data.get(CONF_ATTRIBUTION) or None
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            entry_type=DeviceEntryType.SERVICE,
            name=entry.data[CONF_NAME],
        )
