"""Helpers of the tests."""
from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.swiss_webcams.const import DIRECTORY_URL, DOMAIN

JPEG = b"\xff\xd8\xff\xe0" + b"picture one" * 5
JPEG_2 = b"\xff\xd8\xff\xe0" + b"picture two" * 5
PNG = b"\x89PNG\r\n\x1a\n" + b"picture" * 5
OWN_URL = "https://user:secret@cam.invalid/now.jpg?key=hidden"
OWN = {
    "mode": "image",
    "url": OWN_URL,
    "name": "Village square",
    "view": "panorama_360",
    "interval": 600,
    "attribution": "Image: the village",
}
# Bern, Zurich and Lugano in Swiss coordinates
PLACES = {"AAA": ("Near", 2600000, 1200000), "BBB": ("Middle", 2683000, 1248000), "CCC": ("Far", 2717000, 1096000)}


def feature(station_id: str, name: str, east: float, north: float, picture: str | None = None) -> dict[str, Any]:
    """One camera the way the dataset writes it."""
    link = picture or f"https://pictures.invalid/{station_id}/thumbnail"
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [east, north]},
        "id": station_id,
        "properties": {
            "station_name": name,
            "altitude": "1031.50 m (Height a. ground: 3.50 m)",
            "description": f'<table><tr><td><img src="{link}" alt="Webcam" height="70" /></td></tr></table>',
        },
    }


def directory(*station_ids: str) -> dict[str, Any]:
    """The list, with all three cameras or the given ones."""
    return {
        "type": "FeatureCollection",
        "features": [feature(one, *PLACES[one]) for one in (station_ids or tuple(PLACES))],
    }


def replace(web: AiohttpClientMocker, url: str, **answer: Any) -> None:
    """Answer an address in another way from now on."""
    web._mocks[:] = [mock for mock in web._mocks if str(mock._url) != url]
    web.get(url, **answer)


def serve_directory(web: AiohttpClientMocker, data: Any) -> None:
    replace(web, DIRECTORY_URL, json=data)


def serve_picture(
    web: AiohttpClientMocker, url: str, content: bytes = JPEG, modified: str | None = None
) -> None:
    replace(web, url, content=content, headers={"Last-Modified": modified} if modified else {})


def requests(web: AiohttpClientMocker, url: str) -> int:
    """How often an address was asked for."""
    return sum(1 for call in web.mock_calls if str(call[1]) == url)


def weather_entry(*stations: str) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="MeteoSwiss",
        unique_id="weather",
        data={"mode": "weather", "stations": list(stations)},
        entry_id="weather01",
    )


def own_entry(**changes: Any) -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, title="Village square", data={**OWN, **changes}, entry_id="own01")


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
