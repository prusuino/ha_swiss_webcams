"""Serving of the bundled card and dashboard strategy.

The frontend/ directory of this integration is served under a static URL.
Registering the file as a dashboard resource is left to the user: an
integration must not write into the dashboard configuration. The README
documents the one-time registration.

The file is served with "Cache-Control: no-cache" (see static_files.py), so
an updated file arrives on its own, without a version on the URL.
"""
from __future__ import annotations

from pathlib import Path

from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .static_files import async_serve_files

FRONTEND_URL_BASE = f"/{DOMAIN}_files"
CARD_FILENAME = "swiss-webcam-card.js"
CARD_URL = f"{FRONTEND_URL_BASE}/{CARD_FILENAME}"
_SERVED_FLAG = f"{DOMAIN}_frontend_served"


async def async_serve_frontend(hass: HomeAssistant) -> None:
    """Serve the frontend/ directory under FRONTEND_URL_BASE.

    Idempotent per HA run; safe to call from every config entry setup."""
    if hass.data.get(_SERVED_FLAG):
        return
    # Claimed before the await so concurrent entry setups do not register
    # twice; released again below if the registration does not go through,
    # so the next entry setup retries instead of remembering a failure as done.
    hass.data[_SERVED_FLAG] = True

    frontend_dir = Path(__file__).parent / "frontend"
    registered = False
    try:
        await async_serve_files(hass, FRONTEND_URL_BASE, frontend_dir)
        registered = True
    finally:
        if not registered:
            hass.data.pop(_SERVED_FLAG, None)
