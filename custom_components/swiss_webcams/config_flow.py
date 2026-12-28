"""Setup: pick weather cameras of MeteoSwiss, or enter an own camera."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import SOURCE_RECONFIGURE, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_NAME, CONF_URL
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from yarl import URL

from .api import NotAnImageError, Picture, Station, WebcamError, async_fetch_directory, distance_km
from .const import (
    CONF_ATTRIBUTION,
    CONF_INTERVAL,
    CONF_MODE,
    CONF_STATIONS,
    CONF_VIEW,
    DEFAULT_INTERVAL_S,
    DOMAIN,
    MAX_INTERVAL_S,
    MIN_INTERVAL_S,
    MODE_IMAGE,
    MODE_WEATHER,
    VIEW_IMAGE,
    VIEWS,
)

try:  # Home Assistant 2026.10 and newer validate with probatio
    import probatio as vol
except ImportError:  # pragma: no cover - older Home Assistant
    import voluptuous as vol  # type: ignore[no-redef]

TITLE_WEATHER = "MeteoSwiss"


def _is_web_address(text: str) -> bool:
    try:
        url = URL(text)
    except ValueError:
        return False
    return url.scheme in ("http", "https") and bool(url.host)


def _own_schema(values: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_URL, default=values.get(CONF_URL, vol.UNDEFINED)): TextSelector(
                TextSelectorConfig(type=TextSelectorType.URL)
            ),
            vol.Required(CONF_NAME, default=values.get(CONF_NAME, vol.UNDEFINED)): TextSelector(),
            vol.Required(CONF_VIEW, default=values.get(CONF_VIEW, VIEW_IMAGE)): SelectSelector(
                SelectSelectorConfig(options=list(VIEWS), translation_key=CONF_VIEW, mode=SelectSelectorMode.DROPDOWN)
            ),
            vol.Required(CONF_INTERVAL, default=values.get(CONF_INTERVAL, DEFAULT_INTERVAL_S)): NumberSelector(
                NumberSelectorConfig(
                    min=MIN_INTERVAL_S,
                    max=MAX_INTERVAL_S,
                    step=1,
                    unit_of_measurement="s",
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Optional(
                CONF_ATTRIBUTION, description={"suggested_value": values.get(CONF_ATTRIBUTION)}
            ): TextSelector(),
        }
    )


class SwissWebcamsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up the integration."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose what to add."""
        return self.async_show_menu(step_id="user", menu_options=[MODE_WEATHER, MODE_IMAGE])

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change an entry."""
        if self._get_reconfigure_entry().data[CONF_MODE] == MODE_WEATHER:
            return await self.async_step_weather()
        return await self.async_step_image()

    async def async_step_weather(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick weather cameras, the nearest first."""
        changing = self.source == SOURCE_RECONFIGURE
        if not changing:
            await self.async_set_unique_id(MODE_WEATHER)
            self._abort_if_unique_id_configured()
        try:
            stations = await async_fetch_directory(async_get_clientsession(self.hass))
        except WebcamError:
            return self.async_abort(reason="cannot_connect")

        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input[CONF_STATIONS]:
                data = {CONF_MODE: MODE_WEATHER, CONF_STATIONS: user_input[CONF_STATIONS]}
                if changing:
                    return self.async_update_reload_and_abort(self._get_reconfigure_entry(), data=data)
                return self.async_create_entry(title=TITLE_WEATHER, data=data)
            errors[CONF_STATIONS] = "no_camera"

        ordered = self._by_distance(stations)
        chosen = [ordered[0][1].station_id]
        if changing:
            # a camera that is gone cannot be picked again and drops out here
            chosen = [one for one in self._get_reconfigure_entry().data[CONF_STATIONS] if one in stations]
        return self.async_show_form(
            step_id=MODE_WEATHER,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATIONS, default=chosen): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=station.station_id, label=f"{station.name} ({distance:.0f} km)")
                                for distance, station in ordered
                            ],
                            multiple=True,
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
            errors=errors,
        )

    def _by_distance(self, stations: dict[str, Station]) -> list[tuple[float, Station]]:
        home = self.hass.config
        return sorted(
            (
                (distance_km(home.latitude, home.longitude, station.latitude, station.longitude), station)
                for station in stations.values()
            ),
            key=lambda item: (item[0], item[1].name),
        )

    async def async_step_image(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Enter the address of a picture."""
        changing = self.source == SOURCE_RECONFIGURE
        values: Mapping[str, Any] = self._get_reconfigure_entry().data if changing else {}
        errors: dict[str, str] = {}
        if user_input is not None:
            values = user_input
            data = {
                CONF_MODE: MODE_IMAGE,
                CONF_URL: user_input[CONF_URL].strip(),
                CONF_NAME: user_input[CONF_NAME].strip(),
                CONF_VIEW: user_input[CONF_VIEW],
                CONF_INTERVAL: int(user_input[CONF_INTERVAL]),
                CONF_ATTRIBUTION: (user_input.get(CONF_ATTRIBUTION) or "").strip(),
            }
            if not changing or data[CONF_URL] != self._get_reconfigure_entry().data[CONF_URL]:
                self._async_abort_entries_match({CONF_URL: data[CONF_URL]})
            if not data[CONF_NAME]:
                errors[CONF_NAME] = "no_name"
            if error := await self._async_check(data[CONF_URL]):
                errors[CONF_URL] = error
            if not errors:
                if changing:
                    return self.async_update_reload_and_abort(
                        self._get_reconfigure_entry(), title=data[CONF_NAME], data=data
                    )
                return self.async_create_entry(title=data[CONF_NAME], data=data)
        return self.async_show_form(step_id=MODE_IMAGE, data_schema=_own_schema(values), errors=errors)

    async def _async_check(self, url: str) -> str | None:
        """Read the picture once: the error to show, or None."""
        if not _is_web_address(url):
            return "invalid_url"
        try:
            await Picture(async_get_clientsession(self.hass), url, MIN_INTERVAL_S).async_check()
        except NotAnImageError:
            return "not_an_image"
        except WebcamError:
            return "cannot_connect"
        return None
