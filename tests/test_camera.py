"""The entities, the notices and the diagnostics."""
from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.components.camera import async_get_image
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.swiss_webcams import api
from custom_components.swiss_webcams.const import DIRECTORY_URL, DOMAIN
from custom_components.swiss_webcams.diagnostics import async_get_config_entry_diagnostics

from .common import (
    JPEG,
    JPEG_2,
    OWN_URL,
    PNG,
    directory,
    own_entry,
    replace,
    requests,
    serve_directory,
    serve_picture,
    setup,
    weather_entry,
)

NEAR = "https://pictures.invalid/AAA"
MODIFIED = "Mon, 28 Dec 2026 09:02:16 GMT"


async def _later(hass, freezer, seconds: float) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.mark.parametrize(("language", "source"), [("de", "Quelle: MeteoSchweiz"), ("ja", "Source: MeteoSwiss")])
async def test_weather_camera(hass, web, language, source) -> None:
    hass.config.language = language
    serve_picture(web, NEAR, JPEG, MODIFIED)
    entry = await setup(hass, weather_entry("AAA", "BBB"))
    assert entry.state is ConfigEntryState.LOADED
    assert requests(web, NEAR) == 0  # nobody has looked yet
    state = hass.states.get("camera.near")
    assert state.attributes["attribution"] == source
    assert state.attributes["view"] == "panorama" and state.attributes["picture_time"] is None
    assert (await async_get_image(hass, "camera.near")).content == JPEG
    state = hass.states.get("camera.near")
    assert state.attributes["picture_time"] == "2026-12-28T09:02:16+00:00"
    assert state.attributes["altitude"] == 1031.5 and state.attributes["station_id"] == "AAA"
    assert "secret" not in str(state.attributes)
    device = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)[0]
    assert device.name == "Near" and device.configuration_url.endswith("station=AAA")


async def test_own_camera(hass, web) -> None:
    serve_picture(web, OWN_URL, PNG)
    await setup(hass, own_entry())
    state = hass.states.get("camera.village_square")
    assert state.attributes["view"] == "panorama_360" and state.attributes["attribution"] == "Image: the village"
    assert "cam.invalid" not in str(state.attributes)
    image = await async_get_image(hass, "camera.village_square")
    assert (image.content, image.content_type) == (PNG, "image/png")


async def test_the_picture_fails_and_comes_back(hass, web, freezer, caplog) -> None:
    await setup(hass, weather_entry("AAA"))
    with patch.object(api, "monotonic", return_value=1000.0) as clock:
        await async_get_image(hass, "camera.near")
        clock.return_value += 700
        replace(web, NEAR, status=500)
        with pytest.raises(HomeAssistantError):
            await async_get_image(hass, "camera.near")
        assert hass.states.get("camera.near").state == "unavailable"
        for _ in range(2):  # still gone: said once
            clock.return_value += 300
            await _later(hass, freezer, 301)
        assert caplog.text.count("cannot be read") == 1 and "HTTP 500" in caplog.text
        assert "pictures.invalid" not in caplog.text.replace("https://pictures.invalid/AAA/thumbnail", "")
        serve_picture(web, NEAR, JPEG_2)
        clock.return_value += 300
        await _later(hass, freezer, 301)
        assert hass.states.get("camera.near").state != "unavailable"
        asked = requests(web, NEAR)
        clock.return_value += 3000
        await _later(hass, freezer, 301)
        assert requests(web, NEAR) == asked  # a camera that works is not polled


async def test_a_replaced_address_is_found(hass, web, freezer) -> None:
    await setup(hass, weather_entry("AAA"))
    replace(web, NEAR, status=404)
    moved = directory("AAA")
    moved["features"][0]["properties"]["description"] = '<img src="https://pictures.invalid/moved/thumbnail">'
    serve_directory(web, moved)
    serve_picture(web, "https://pictures.invalid/moved", JPEG_2)
    with pytest.raises(HomeAssistantError):
        await async_get_image(hass, "camera.near")
    await _later(hass, freezer, 30)
    await _later(hass, freezer, 301)
    assert (await async_get_image(hass, "camera.near")).content == JPEG_2


async def test_a_camera_leaves_the_list_and_returns(hass, web, freezer) -> None:
    entry = await setup(hass, weather_entry("AAA", "BBB"))
    serve_directory(web, directory("BBB"))
    await _later(hass, freezer, 12 * 3600 + 60)
    assert hass.states.get("camera.near").state == "unavailable"
    issues = ir.async_get(hass).issues
    issue = issues[(DOMAIN, "station_gone_AAA")]
    assert issue.translation_placeholders == {"station": "Near"}
    # the list itself out of reach changes nothing
    replace(web, DIRECTORY_URL, status=500)
    await _later(hass, freezer, 12 * 3600 + 60)
    assert hass.states.get("camera.middle").state != "unavailable"
    # restart while it is gone, then it comes back
    serve_directory(web, directory("BBB"))
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert issues[(DOMAIN, "station_gone_AAA")].translation_placeholders == {"station": "AAA"}
    serve_directory(web, directory())
    await _later(hass, freezer, 12 * 3600 + 60)
    assert (DOMAIN, "station_gone_AAA") not in issues
    assert hass.states.get("camera.near").state != "unavailable"


async def test_dropped_cameras_leave_nothing_behind(hass, web) -> None:
    entry = await setup(hass, weather_entry("AAA", "GONE"))
    issues = ir.async_get(hass).issues
    assert (DOMAIN, "station_gone_GONE") in issues
    hass.config_entries.async_update_entry(entry, data={**entry.data, "stations": ["BBB"]})
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert [device.name for device in devices] == ["Middle"]
    assert (DOMAIN, "station_gone_GONE") not in issues
    serve_directory(web, directory("AAA"))
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert (DOMAIN, "station_gone_BBB") in issues
    assert await hass.config_entries.async_remove(entry.entry_id)
    assert not [key for key in issues if key[0] == DOMAIN]


async def test_setup_waits_for_the_network(hass, web) -> None:
    replace(web, DIRECTORY_URL, status=500)
    replace(web, OWN_URL, status=500)
    weather, own = await setup(hass, weather_entry("AAA")), await setup(hass, own_entry())
    assert weather.state is own.state is ConfigEntryState.SETUP_RETRY
    assert weather.error_reason_translation_key == "list_unreachable"
    assert own.error_reason_translation_key == "camera_unreachable"
    assert own.error_reason_translation_placeholders == {"error": "HTTP 500"}


async def test_the_card_never_blocks_the_cameras(hass, web, caplog) -> None:
    with patch("custom_components.swiss_webcams.async_serve_frontend", side_effect=RuntimeError("broken")):
        entry = await setup(hass, weather_entry("AAA"))
    assert entry.state is ConfigEntryState.LOADED and "Serving the bundled card failed" in caplog.text


async def test_the_card_is_served(hass, web, hass_client_no_auth) -> None:
    await setup(hass, weather_entry("AAA"))
    client = await hass_client_no_auth()
    answer = await client.get("/swiss_webcams_files/swiss-webcam-card.js")
    assert answer.status == 200 and "swiss-webcam-card" in await answer.text()


async def test_diagnostics_keep_the_address_at_home(hass, web) -> None:
    serve_picture(web, OWN_URL, JPEG, MODIFIED)
    weather, own = await setup(hass, weather_entry("AAA", "GONE")), await setup(hass, own_entry())
    await async_get_image(hass, "camera.village_square")
    text = json.dumps(await async_get_config_entry_diagnostics(hass, own))
    assert not [word for word in ("secret", "cam.invalid", "illage") if word in text]
    assert '"bytes": 59' in text
    data = await async_get_config_entry_diagnostics(hass, weather)
    assert data["list"] == {"read": True, "cameras": ["AAA", "BBB", "CCC"]}
    assert [camera["station_id"] for camera in data["cameras"]] == ["AAA"]


async def test_a_slow_picture_is_not_started_again_by_every_request(hass, web) -> None:
    """The download takes longer than Home Assistant waits for a picture."""
    await setup(hass, weather_entry("AAA"))
    release = asyncio.Event()
    fetch = api.Picture._async_fetch

    async def slow(self: api.Picture) -> bool:
        await release.wait()
        return await fetch(self)

    with patch.object(api.Picture, "_async_fetch", slow):
        for _ in range(3):  # the card asks again and again
            with pytest.raises(HomeAssistantError):
                await async_get_image(hass, "camera.near", timeout=0.01)
        assert hass.states.get("camera.near").state != "unavailable"
        release.set()
        await hass.async_block_till_done(wait_background_tasks=True)
    assert requests(web, NEAR) == 1
    assert (await async_get_image(hass, "camera.near")).content == JPEG
    assert requests(web, NEAR) == 1


async def test_a_slow_picture_that_never_arrives_makes_the_camera_unavailable(hass, web, caplog) -> None:
    await setup(hass, weather_entry("AAA"))
    release = asyncio.Event()

    async def slow(self: api.Picture) -> bool:
        await release.wait()
        raise api.WebcamError("timeout")

    with patch.object(api.Picture, "_async_fetch", slow):
        with pytest.raises(HomeAssistantError):
            await async_get_image(hass, "camera.near", timeout=0.01)
        release.set()
        await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("camera.near").state == "unavailable"
    assert caplog.text.count("cannot be read: timeout") == 1


async def test_an_unloaded_entry_leaves_no_download_behind(hass, web) -> None:
    entry = await setup(hass, weather_entry("AAA"))
    release = asyncio.Event()
    cancelled: list[int] = []

    async def slow(self: api.Picture) -> bool:
        try:
            await release.wait()
        except asyncio.CancelledError:
            cancelled.append(1)
            raise
        return True

    with patch.object(api.Picture, "_async_fetch", slow):
        with pytest.raises(HomeAssistantError):
            await async_get_image(hass, "camera.near", timeout=0.01)
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert cancelled == [1]
