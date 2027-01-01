"""Requests of the integration: the list of weather cameras and the pictures.

Nothing here knows Home Assistant. Error messages never repeat an address:
the one of an own camera can hold a password.
"""
from __future__ import annotations

import asyncio
import math
import re
from collections.abc import Callable, Coroutine, Mapping
from dataclasses import dataclass
from datetime import datetime
from email.utils import parsedate_to_datetime
from html import unescape
from time import monotonic
from typing import Any

import aiohttp

from .const import DIRECTORY_URL, MIN_INTERVAL_S

TIMEOUT = aiohttp.ClientTimeout(total=30)
MAX_PICTURE_BYTES = 25 * 1024 * 1024
KEEP_S = 1800.0  # a picture nobody looks at is kept that long

_PICTURE_LINK = re.compile(r"<img[^>]+src=[\"'](https://[^\"']+)[\"']", re.IGNORECASE)
_ALTITUDE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*m\b")
_THUMBNAIL = "/thumbnail"


class WebcamError(Exception):
    """A request failed; the text says why, without the address."""


class NotAnImageError(WebcamError):
    """The address answered with something else than a picture."""


class NotFoundError(WebcamError):
    """The address does not exist (any more)."""


@dataclass(frozen=True)
class Station:
    """One weather camera of MeteoSwiss."""

    station_id: str
    name: str
    url: str  # of the current picture
    latitude: float
    longitude: float
    altitude: float | None


def describe_error(err: BaseException) -> str:
    """What went wrong with a request, in a few words. Not str(err): aiohttp
    writes the address of the request into some of its messages."""
    if isinstance(err, aiohttp.ClientResponseError):
        return f"HTTP {err.status}"
    if isinstance(err, TimeoutError):
        return "timeout"
    if isinstance(err, WebcamError):
        return str(err)
    return type(err).__name__


def lv95_to_wgs84(east: float, north: float) -> tuple[float, float]:
    """Swiss coordinates to latitude and longitude (approximation of
    swisstopo, better than one metre inside Switzerland)."""
    y = (east - 2_600_000.0) / 1_000_000.0
    x = (north - 1_200_000.0) / 1_000_000.0
    lon = 2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x**2 - 0.0436 * y**3
    lat = 16.9023892 + 3.238272 * x - 0.270978 * y**2 - 0.002528 * x**2 - 0.0447 * y**2 * x - 0.0140 * x**3
    return lat * 100.0 / 36.0, lon * 100.0 / 36.0


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance between two places."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin((phi2 - phi1) / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def _station(feature: Mapping[str, Any]) -> Station:
    properties = feature["properties"]
    link = _PICTURE_LINK.search(properties["description"])
    if link is None:
        raise ValueError("no picture")
    # The dataset links the small preview; the picture itself is one level up.
    url = unescape(link.group(1)).removesuffix(_THUMBNAIL)
    east, north = feature["geometry"]["coordinates"][:2]
    latitude, longitude = lv95_to_wgs84(float(east), float(north))
    altitude = _ALTITUDE.match(str(properties.get("altitude") or ""))
    return Station(
        station_id=str(feature["id"]),
        name=str(properties["station_name"]).strip(),
        url=url,
        latitude=latitude,
        longitude=longitude,
        altitude=float(altitude.group(1)) if altitude else None,
    )


def parse_directory(data: Any) -> dict[str, Station]:
    """The weather cameras by station id. One that cannot be read is left out."""
    features = data.get("features") if isinstance(data, dict) else None
    if not isinstance(features, list):
        raise WebcamError("unexpected content")
    stations: dict[str, Station] = {}
    for feature in features:
        try:
            station = _station(feature)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        stations[station.station_id] = station
    if not stations:
        raise WebcamError("no cameras in the list")
    return stations


async def async_fetch_directory(session: aiohttp.ClientSession) -> dict[str, Station]:
    """Read the list of weather cameras."""
    try:
        async with session.get(DIRECTORY_URL, timeout=TIMEOUT) as response:
            response.raise_for_status()
            data = await response.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise WebcamError(describe_error(err)) from err
    return parse_directory(data)


def picture_type(content: bytes) -> str | None:
    """Content type of a picture, by its first bytes."""
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    return None


def _header_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        found = parsedate_to_datetime(value)
    except ValueError:
        return None
    return found if found.tzinfo else None


class Picture:
    """The current picture of one camera, read when somebody looks at it.

    A picture is kept until the next one can be there, so any number of
    dashboards costs one request per new picture. When the server says that
    nothing has changed, nothing is transferred.

    The download runs in a task of its own, one per camera. A request that
    is given up (Home Assistant waits about ten seconds for a picture, the
    download may take longer) does not stop it: the picture is there for the
    next request, and requests that come in meanwhile wait for the same
    download and never start a second one.
    """

    def __init__(self, session: aiohttp.ClientSession, url: str, interval_s: int) -> None:
        self.url = url
        self.interval_s = max(MIN_INTERVAL_S, interval_s)
        self.content: bytes | None = None
        self.content_type = "image/jpeg"
        self.taken: datetime | None = None  # when the server got the picture
        self.error: WebcamError | None = None  # of the last request
        self._session = session
        self._modified: str | None = None
        self._next = 0.0  # monotonic; no request before that
        self._seen = 0.0  # monotonic; when somebody looked last
        self._download: asyncio.Task[None] | None = None
        # How the download task is started; whoever owns the picture can make
        # it a task that ends with the owner.
        self.create_task: Callable[[Coroutine[Any, Any, None]], asyncio.Task[None]] = asyncio.create_task
        # Called after every download, also when no request waited for it.
        self.on_read: Callable[[], None] | None = None

    def set_url(self, url: str) -> None:
        """Use another address from now on."""
        if url != self.url:
            self.url = url
            self._modified = None
            self._next = 0.0

    async def async_get(self) -> bytes | None:
        """The current picture; the last one when the request fails."""
        self._seen = monotonic()
        download = self._download
        if download is None:
            if monotonic() < self._next:
                return self.content
            download = self.create_task(self._async_download())
            # A task that starts eagerly may already be through.
            if not download.done():
                self._download = download
        # Shielded: when the caller is cancelled, the download goes on.
        await asyncio.shield(download)
        return self.content

    async def _async_download(self) -> None:
        """Read the picture and note the outcome; runs once at a time."""
        try:
            try:
                changed = await self._async_fetch()
            except WebcamError as err:
                self.error = err
                self._next = monotonic() + MIN_INTERVAL_S
            else:
                self.error = None
                self._next = monotonic() + self._wait(changed)
        finally:
            self._download = None
        if self.on_read is not None:
            self.on_read()

    async def async_check(self) -> None:
        """Is there a picture? Reads only its beginning."""
        try:
            async with self._session.get(self.url, timeout=TIMEOUT) as response:
                _raise_for_status(response)
                await _async_read(response, only_check=True)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise WebcamError(describe_error(err)) from err

    def forget_if_unseen(self) -> None:
        """Free the memory when nobody has looked for a while."""
        if self.content is not None and monotonic() - self._seen > max(KEEP_S, self.interval_s):
            self.content = None
            self._modified = None
            self._next = 0.0

    def _wait(self, changed: bool) -> float:
        """Seconds until it is worth to ask again."""
        if self.taken is None:
            return self.interval_s
        if not changed:  # late, or the camera stands still
            return max(MIN_INTERVAL_S, self.interval_s / 5)
        age = datetime.now(self.taken.tzinfo).timestamp() - self.taken.timestamp()
        return min(self.interval_s, max(MIN_INTERVAL_S, self.interval_s + 30 - age))

    async def _async_fetch(self) -> bool:
        """Read the picture; False when it is still the same."""
        headers = {"If-Modified-Since": self._modified} if self._modified and self.content else {}
        try:
            async with self._session.get(self.url, timeout=TIMEOUT, headers=headers) as response:
                if response.status == 304:
                    return False
                _raise_for_status(response)
                content = await _async_read(response)
                modified = response.headers.get("Last-Modified")
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise WebcamError(describe_error(err)) from err
        content_type = picture_type(content)
        if content_type is None:
            raise NotAnImageError("not a picture")
        changed = content != self.content
        self.content = content
        self.content_type = content_type
        self.taken = _header_time(modified)
        self._modified = modified if self.taken else None
        return changed


def _raise_for_status(response: aiohttp.ClientResponse) -> None:
    if response.status in (404, 410):
        raise NotFoundError(f"HTTP {response.status}")
    response.raise_for_status()


async def _async_read(response: aiohttp.ClientResponse, only_check: bool = False) -> bytes:
    """The body, up to the size a picture can have (a video stream never ends)."""
    content = bytearray()
    checked = False
    async for chunk in response.content.iter_chunked(65536):
        content += chunk
        if not checked and len(content) >= 12:
            if picture_type(bytes(content[:12])) is None:
                raise NotAnImageError("not a picture")
            checked = True
        if checked and only_check:
            return b""
        if len(content) > MAX_PICTURE_BYTES:
            raise NotAnImageError("too large for a picture")
    if not checked:
        raise NotAnImageError("not a picture")
    return bytes(content)
