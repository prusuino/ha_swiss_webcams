"""An invented MeteoSwiss list with three cameras and pictures to go with it.

Every request is answered by `web` (aiohttp mocker); nothing leaves the test.
"""
from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .common import directory, serve_directory, serve_picture


@pytest.fixture
async def web(hass: HomeAssistant, enable_custom_integrations: Any, aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """The list and the pictures of all its cameras, for a home in Bern."""
    hass.config.latitude, hass.config.longitude = 46.948, 7.4474
    serve_directory(aioclient_mock, directory())
    for station_id in ("AAA", "BBB", "CCC"):
        serve_picture(aioclient_mock, f"https://pictures.invalid/{station_id}")
    return aioclient_mock
