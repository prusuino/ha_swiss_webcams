"""Reading the list and the pictures."""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from unittest.mock import patch

import aiohttp
import pytest
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.swiss_webcams import api
from custom_components.swiss_webcams.api import NotAnImageError, NotFoundError, Picture, WebcamError

from .common import JPEG, JPEG_2, OWN_URL, PNG, PLACES, directory, feature, replace, requests, serve_directory, serve_picture

URL = "https://pictures.invalid/AAA"


def test_swiss_coordinates() -> None:
    # the example swisstopo gives with the formulas
    latitude, longitude = api.lv95_to_wgs84(2700000, 1100000)
    assert latitude == pytest.approx(46.0441278, abs=5e-6)
    assert longitude == pytest.approx(8.7305, abs=5e-6)
    assert api.distance_km(46.9480, 7.4474, 47.3769, 8.5417) == pytest.approx(95.5, abs=1)


def test_the_list_is_read() -> None:
    stations = api.parse_directory(directory())
    assert list(stations) == ["AAA", "BBB", "CCC"]
    near = stations["AAA"]
    assert (near.name, near.url, near.altitude) == ("Near", URL, 1031.5)  # the picture, not its preview


def test_a_camera_that_cannot_be_read_is_left_out() -> None:
    data = directory()
    data["features"][0]["properties"]["description"] = "no picture"
    data["features"][1]["geometry"] = None
    data["features"][2]["properties"]["altitude"] = None
    stations = api.parse_directory(data)
    assert list(stations) == ["CCC"] and stations["CCC"].altitude is None
    # only encrypted addresses are taken
    with pytest.raises(WebcamError):
        api.parse_directory({"features": [feature("AAA", *PLACES["AAA"], picture="http://pictures.invalid/x")]})


@pytest.mark.parametrize("data", [None, [], {}, {"features": {}}, {"features": []}])
def test_a_list_that_is_none(data: object) -> None:
    with pytest.raises(WebcamError):
        api.parse_directory(data)


def test_errors_never_repeat_the_address() -> None:
    info = aiohttp.RequestInfo(OWN_URL, "GET", {}, OWN_URL)  # type: ignore[arg-type]
    for err in (
        aiohttp.ClientResponseError(info, (), status=503, message=OWN_URL),
        aiohttp.InvalidURL(OWN_URL),
        aiohttp.ClientError(OWN_URL),
        TimeoutError(OWN_URL),
    ):
        assert "secret" not in api.describe_error(err) and "cam.invalid" not in api.describe_error(err)
    assert api.describe_error(aiohttp.ClientResponseError(info, (), status=503)) == "HTTP 503"


@pytest.mark.parametrize(
    ("content", "expected"),
    [(JPEG, "image/jpeg"), (PNG, "image/png"), (b"GIF89a....", "image/gif"), (b"RIFF1234WEBPVP8 ", "image/webp"), (b"<html>", None)],
)
def test_the_kind_of_picture(content: bytes, expected: str | None) -> None:
    assert api.picture_type(content) == expected


async def test_one_request_per_new_picture(hass, web, freezer) -> None:
    now = datetime.now(UTC)
    serve_picture(web, URL, JPEG, format_datetime(now - timedelta(minutes=4), usegmt=True))
    picture = Picture(async_get_clientsession(hass), URL, 600)
    with patch.object(api, "monotonic", return_value=1000.0) as clock:
        assert await picture.async_get() == JPEG
        assert await picture.async_get() == JPEG
        assert requests(web, URL) == 1
        # taken 4 minutes ago: the next one is there in 6 minutes and 30 seconds
        clock.return_value = 1000.0 + 385
        await picture.async_get()
        assert requests(web, URL) == 1
        clock.return_value = 1000.0 + 395
        replace(web, URL, status=304)
        assert await picture.async_get() == JPEG
        assert requests(web, URL) == 2
        assert "If-Modified-Since" in web.mock_calls[-1][3]
        # nothing new yet: asked again after a fifth of the interval
        clock.return_value += 100
        await picture.async_get()
        assert requests(web, URL) == 2
        clock.return_value += 30
        serve_picture(web, URL, JPEG_2)
        assert await picture.async_get() == JPEG_2
        assert picture.taken is None  # this server gives no time
        clock.return_value += 599
        await picture.async_get()
        assert requests(web, URL) == 3


async def test_the_last_picture_survives_an_error(hass, web) -> None:
    picture = Picture(async_get_clientsession(hass), URL, 10)
    assert picture.interval_s == 60  # never more often than once a minute
    with patch.object(api, "monotonic", return_value=1000.0) as clock:
        await picture.async_get()
        for answer, kind in (
            ({"status": 500}, WebcamError),
            ({"status": 404}, NotFoundError),
            ({"exc": TimeoutError()}, WebcamError),
            ({"content": b"<html>not a picture at all</html>"}, NotAnImageError),
            ({"content": b""}, NotAnImageError),
        ):
            clock.return_value += 61
            replace(web, URL, **answer)
            assert await picture.async_get() == JPEG
            assert isinstance(picture.error, kind)
        clock.return_value += 61
        serve_picture(web, URL, PNG)
        assert await picture.async_get() == PNG
        assert picture.error is None and picture.content_type == "image/png"


async def test_a_stream_without_end_is_no_picture(hass, web) -> None:
    serve_picture(web, URL, JPEG * 10)
    picture = Picture(async_get_clientsession(hass), URL, 600)
    with patch.object(api, "MAX_PICTURE_BYTES", 100):
        assert await picture.async_get() is None
    assert isinstance(picture.error, NotAnImageError)


async def test_a_picture_nobody_looks_at_is_dropped(hass, web) -> None:
    picture = Picture(async_get_clientsession(hass), URL, 600)
    with patch.object(api, "monotonic", return_value=5000.0) as clock:
        await picture.async_get()
        clock.return_value += 1700
        picture.forget_if_unseen()
        assert picture.content == JPEG
        clock.return_value += 200
        picture.forget_if_unseen()
        assert picture.content is None
        assert await picture.async_get() == JPEG and requests(web, URL) == 2


async def test_a_check_reads_only_the_beginning(hass, web) -> None:
    picture = Picture(async_get_clientsession(hass), URL, 600)
    await picture.async_check()
    assert picture.content is None
    for answer, kind in (({"status": 404}, NotFoundError), ({"status": 500}, WebcamError), ({"content": b"\xff"}, NotAnImageError)):
        replace(web, URL, **answer)
        with pytest.raises(kind):
            await picture.async_check()


async def test_a_new_address_is_used_at_once(hass, web) -> None:
    picture = Picture(async_get_clientsession(hass), URL, 600)
    await picture.async_get()
    serve_picture(web, "https://pictures.invalid/new", JPEG_2, "nonsense")
    picture.set_url(URL)
    assert await picture.async_get() == JPEG
    picture.set_url("https://pictures.invalid/new")
    assert await picture.async_get() == JPEG_2
    assert picture.taken is None


async def test_the_list_cannot_be_read(hass, web) -> None:
    replace(web, api.DIRECTORY_URL, text="no json")
    with pytest.raises(WebcamError):
        await api.async_fetch_directory(async_get_clientsession(hass))
    serve_directory(web, directory("BBB"))
    assert list(await api.async_fetch_directory(async_get_clientsession(hass))) == ["BBB"]


def _slow(picture: Picture) -> tuple[asyncio.Event, list[int]]:
    """Let the download of this picture wait until the event is set."""
    release = asyncio.Event()
    started: list[int] = []
    fetch = picture._async_fetch

    async def slow() -> bool:
        started.append(1)
        await release.wait()
        return await fetch()

    picture._async_fetch = slow  # type: ignore[method-assign]
    return release, started


async def _until(condition) -> None:
    async with asyncio.timeout(5):
        while not condition():
            await asyncio.sleep(0)


async def test_a_request_that_is_given_up_does_not_stop_the_download(hass, web) -> None:
    """Home Assistant cancels a picture request after about ten seconds."""
    picture = Picture(async_get_clientsession(hass), URL, 600)
    release, started = _slow(picture)
    first = asyncio.create_task(picture.async_get())
    await _until(lambda: started)
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    # The next refresh of the card joins the download that is still running.
    second = asyncio.create_task(picture.async_get())
    third = asyncio.create_task(picture.async_get())
    await asyncio.sleep(0)
    assert len(started) == 1
    release.set()
    assert await second == JPEG and await third == JPEG
    assert await picture.async_get() == JPEG
    assert len(started) == 1 and requests(web, URL) == 1 and picture.error is None


async def test_a_slow_picture_arrives_although_nobody_waited_for_it(hass, web) -> None:
    picture = Picture(async_get_clientsession(hass), URL, 600)
    release, started = _slow(picture)
    done: list[int] = []
    picture.on_read = lambda: done.append(1)
    request = asyncio.create_task(picture.async_get())
    await _until(lambda: started)
    request.cancel()
    with pytest.raises(asyncio.CancelledError):
        await request
    assert picture.content is None
    release.set()
    await _until(lambda: done)
    assert picture.content == JPEG and picture.error is None and done == [1]
    assert await picture.async_get() == JPEG and requests(web, URL) == 1


async def test_a_download_that_times_out_is_a_failure_even_if_nobody_waited(hass, web) -> None:
    replace(web, URL, exc=TimeoutError())
    picture = Picture(async_get_clientsession(hass), URL, 600)
    release, started = _slow(picture)
    done: list[int] = []
    picture.on_read = lambda: done.append(1)
    request = asyncio.create_task(picture.async_get())
    await _until(lambda: started)
    request.cancel()
    with pytest.raises(asyncio.CancelledError):
        await request
    release.set()
    await _until(lambda: done)
    assert isinstance(picture.error, WebcamError) and str(picture.error) == "timeout"
    # Not asked again before the shortest interval is over.
    assert await picture.async_get() is None and len(started) == 1
