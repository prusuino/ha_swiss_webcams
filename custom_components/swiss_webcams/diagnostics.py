"""Diagnostics download: what an entry holds and how its cameras do.

The address, the name and the source of an own camera are hidden; an address
can hold a password, and the names tell where somebody looks.
"""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_NAME, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import CONF_ATTRIBUTION
from .coordinator import SwissWebcamsConfigEntry, WeatherCameras

HIDDEN = {CONF_URL, CONF_NAME, CONF_ATTRIBUTION}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: SwissWebcamsConfigEntry) -> dict[str, Any]:
    """The facts for an issue report."""
    out: dict[str, Any] = {"entry": async_redact_data(dict(entry.data), HIDDEN)}
    source = entry.runtime_data
    if isinstance(source, WeatherCameras):
        out["list"] = {"read": source.last_update_success, "cameras": sorted(source.data)}
    else:
        out["picture"] = {
            "type": source.content_type,
            "bytes": len(source.content or b""),
            "taken": source.taken.isoformat() if source.taken else None,
            "error": str(source.error) if source.error else None,
        }
    registry = er.async_get(hass)
    cameras = []
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        state = hass.states.get(entity.entity_id)
        cameras.append(
            {
                "state": state.state if state else None,
                "picture_time": state.attributes.get("picture_time") if state else None,
                "station_id": state.attributes.get("station_id") if state else None,
                "disabled": entity.disabled,
            }
        )
    out["cameras"] = cameras
    return out
