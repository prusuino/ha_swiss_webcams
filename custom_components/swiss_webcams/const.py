"""Constants for the Swiss Webcams integration."""
from __future__ import annotations

from datetime import timedelta

DOMAIN = "swiss_webcams"

# What an entry holds: the weather cameras of MeteoSwiss, or one own camera
CONF_MODE = "mode"
MODE_WEATHER = "weather"
MODE_IMAGE = "image"

CONF_STATIONS = "stations"
CONF_INTERVAL = "interval"
CONF_VIEW = "view"
CONF_ATTRIBUTION = "attribution"

# How the card shows a picture
VIEW_IMAGE = "image"  # an ordinary picture, shown whole
VIEW_PANORAMA = "panorama"  # wider than the card, with a left and a right end
VIEW_PANORAMA_360 = "panorama_360"  # all around, the ends meet
VIEWS = (VIEW_IMAGE, VIEW_PANORAMA, VIEW_PANORAMA_360)

# The open dataset "Weather cameras" of MeteoSwiss, written anew every night
DIRECTORY_URL = (
    "https://data.geo.admin.ch/ch.meteoschweiz.messnetz-webcams/ch.meteoschweiz.messnetz-webcams_en.json"
)
DIRECTORY_INTERVAL = timedelta(hours=12)
WEATHER_INTERVAL_S = 600  # MeteoSwiss takes a picture every ten minutes

DEFAULT_INTERVAL_S = 600
MIN_INTERVAL_S = 60
MAX_INTERVAL_S = 86400

ISSUE_STATION_GONE = "station_gone"

# The wording MeteoSwiss asks for, in the language of the system
SOURCE_METEOSWISS = {
    "de": "Quelle: MeteoSchweiz",
    "en": "Source: MeteoSwiss",
    "fr": "Source: MétéoSuisse",
    "it": "Fonte: MeteoSvizzera",
}
