"""Swiss Webcams: the weather cameras of MeteoSwiss, and webcams of your own."""
from __future__ import annotations

import logging

from homeassistant.const import CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import Picture, WebcamError, describe_error
from .const import CONF_INTERVAL, CONF_MODE, CONF_STATIONS, DOMAIN, ISSUE_STATION_GONE, MODE_WEATHER
from .coordinator import SwissWebcamsConfigEntry, WeatherCameras, station_issue
from .frontend import async_serve_frontend

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.CAMERA]


async def async_setup_entry(hass: HomeAssistant, entry: SwissWebcamsConfigEntry) -> bool:
    """Set up the weather cameras, or one own camera."""
    try:
        await async_serve_frontend(hass)
    except Exception:  # noqa: BLE001 - serving the card must never block the cameras
        _LOGGER.exception("Serving the bundled card failed")

    if entry.data[CONF_MODE] == MODE_WEATHER:
        coordinator = WeatherCameras(hass, entry)
        await coordinator.async_config_entry_first_refresh()
        entry.runtime_data = coordinator
        _remove_old_devices(hass, entry)
    else:
        picture = Picture(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_INTERVAL])
        try:
            await picture.async_check()
        except WebcamError as err:
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key="camera_unreachable",
                translation_placeholders={"error": describe_error(err)},
            ) from err
        entry.runtime_data = picture
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _remove_old_devices(hass: HomeAssistant, entry: SwissWebcamsConfigEntry) -> None:
    """Delete the devices of cameras that are no longer selected."""
    registry = dr.async_get(hass)
    wanted = {(DOMAIN, station_id) for station_id in entry.data[CONF_STATIONS]}
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        if not device.identifiers & wanted:
            registry.async_update_device(device.id, remove_config_entry_id=entry.entry_id)
    for domain, issue_id in list(ir.async_get(hass).issues):
        if domain == DOMAIN and issue_id.startswith(f"{ISSUE_STATION_GONE}_"):
            if issue_id not in {station_issue(station_id) for station_id in entry.data[CONF_STATIONS]}:
                ir.async_delete_issue(hass, DOMAIN, issue_id)


async def async_unload_entry(hass: HomeAssistant, entry: SwissWebcamsConfigEntry) -> bool:
    """Unload an entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: SwissWebcamsConfigEntry) -> None:
    """Withdraw the notices of a deleted entry."""
    for station_id in entry.data.get(CONF_STATIONS, []):
        ir.async_delete_issue(hass, DOMAIN, station_issue(station_id))
