"""Setting up and changing entries."""
from __future__ import annotations

from typing import Any

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.swiss_webcams.const import DIRECTORY_URL, DOMAIN

from .common import OWN, OWN_URL, own_entry, replace, serve_picture, setup, weather_entry

FORM = {key: value for key, value in OWN.items() if key != "mode"}


async def _open(hass: HomeAssistant, step: str) -> dict[str, Any]:
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert menu["type"] is FlowResultType.MENU and menu["menu_options"] == ["weather", "image"]
    return await hass.config_entries.flow.async_configure(menu["flow_id"], {"next_step_id": step})


def _select(result: dict[str, Any]) -> tuple[list[str], list[str]]:
    """The offered labels and the preselected cameras."""
    ((key, selector),) = result["data_schema"].schema.items()
    return [option["label"] for option in selector.config["options"]], key.default()


async def test_weather_cameras(hass, web) -> None:
    form = await _open(hass, "weather")
    labels, chosen = _select(form)
    assert labels[0].startswith("Near (") and labels[2].startswith("Far (") and chosen == ["AAA"]
    empty = await hass.config_entries.flow.async_configure(form["flow_id"], {"stations": []})
    assert empty["errors"] == {"stations": "no_camera"}
    done = await hass.config_entries.flow.async_configure(form["flow_id"], {"stations": ["AAA", "CCC"]})
    await hass.async_block_till_done()
    assert done["type"] is FlowResultType.CREATE_ENTRY and done["title"] == "MeteoSwiss"
    assert done["data"] == {"mode": "weather", "stations": ["AAA", "CCC"]}
    assert len(hass.states.async_entity_ids("camera")) == 2
    again = await _open(hass, "weather")
    assert again["type"] is FlowResultType.ABORT and again["reason"] == "already_configured"


async def test_the_list_is_out_of_reach(hass, web) -> None:
    replace(web, DIRECTORY_URL, status=503)
    result = await _open(hass, "weather")
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "cannot_connect"


async def test_another_selection(hass, web) -> None:
    entry = await setup(hass, weather_entry("AAA", "GONE"))
    form = await entry.start_reconfigure_flow(hass)
    assert _select(form)[1] == ["AAA"]  # the camera that is gone drops out
    done = await hass.config_entries.flow.async_configure(form["flow_id"], {"stations": ["BBB"]})
    await hass.async_block_till_done()
    assert done["reason"] == "reconfigure_successful"
    assert entry.data["stations"] == ["BBB"]
    assert hass.states.async_entity_ids("camera") == ["camera.middle"]


async def test_own_camera(hass, web) -> None:
    serve_picture(web, OWN_URL)
    form = await _open(hass, "image")
    done = await hass.config_entries.flow.async_configure(form["flow_id"], {**FORM, "url": f" {OWN_URL} "})
    await hass.async_block_till_done()
    assert done["type"] is FlowResultType.CREATE_ENTRY and done["title"] == "Village square"
    assert done["data"] == OWN
    form = await _open(hass, "image")
    again = await hass.config_entries.flow.async_configure(form["flow_id"], FORM)
    assert again["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("answer", "changes", "errors"),
    [
        ({"status": 500}, {}, {"url": "cannot_connect"}),
        ({"text": "<html>a page, not a picture</html>"}, {}, {"url": "not_an_image"}),
        ({"status": 200}, {"url": "cam.invalid/now.jpg"}, {"url": "invalid_url"}),
        ({"status": 200}, {"url": "http://[broken"}, {"url": "invalid_url"}),
        ({"status": 200}, {"url": "ftp://cam.invalid/x"}, {"url": "invalid_url"}),
    ],
)
async def test_own_camera_that_does_not_work(hass, web, answer, changes, errors) -> None:
    replace(web, OWN_URL, **answer)
    form = await _open(hass, "image")
    result = await hass.config_entries.flow.async_configure(form["flow_id"], {**FORM, **changes})
    assert result["type"] is FlowResultType.FORM and result["errors"] == errors
    serve_picture(web, OWN_URL)
    nameless = await hass.config_entries.flow.async_configure(form["flow_id"], {**FORM, "name": " "})
    assert nameless["errors"] == {"name": "no_name"}
    done = await hass.config_entries.flow.async_configure(form["flow_id"], FORM)
    assert done["type"] is FlowResultType.CREATE_ENTRY


async def test_change_an_own_camera(hass, web) -> None:
    serve_picture(web, OWN_URL)
    serve_picture(web, "https://cam.invalid/other.jpg")
    entry = await setup(hass, own_entry())
    before = hass.states.async_entity_ids("camera")
    form = await entry.start_reconfigure_flow(hass)
    # the same address again is no duplicate; an empty source is allowed
    changed = {key: value for key, value in FORM.items() if key != "attribution"}
    done = await hass.config_entries.flow.async_configure(form["flow_id"], {**changed, "view": "image"})
    await hass.async_block_till_done()
    assert done["reason"] == "reconfigure_successful"
    assert entry.data["view"] == "image" and entry.data["attribution"] == ""
    form = await entry.start_reconfigure_flow(hass)
    other = {**FORM, "url": "https://cam.invalid/other.jpg", "name": "Harbour"}
    await hass.config_entries.flow.async_configure(form["flow_id"], other)
    await hass.async_block_till_done()
    assert entry.title == "Harbour" and hass.states.async_entity_ids("camera") == before  # the same entity
