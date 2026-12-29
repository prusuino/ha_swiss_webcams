![Swiss Webcams](readme_header.png)

# Swiss Webcams

[![marketplace_badge](https://img.shields.io/badge/Marketplace-Default-41BDF5.svg)](https://hacs.xyz/docs/marketplace/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/prusuino/ha_swiss_webcams/blob/main/LICENSE)
[![Release](https://img.shields.io/github/v/release/prusuino/ha_swiss_webcams)](https://github.com/prusuino/ha_swiss_webcams/releases)
[![Validate](https://github.com/prusuino/ha_swiss_webcams/actions/workflows/validate.yml/badge.svg)](https://github.com/prusuino/ha_swiss_webcams/actions/workflows/validate.yml)
[![Tests](https://github.com/prusuino/ha_swiss_webcams/actions/workflows/tests.yml/badge.svg)](https://github.com/prusuino/ha_swiss_webcams/actions/workflows/tests.yml)
[![Home Assistant](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fprusuino%2Fha_swiss_webcams%2Fmain%2Fhacs.json&query=%24.homeassistant&label=Home%20Assistant&suffix=%2B&color=41BDF5)](https://www.home-assistant.io/)
[![Quality scale](https://img.shields.io/badge/Quality%20Scale-Platinum-e5e4e2.svg)](https://developers.home-assistant.io/docs/core/integration-quality-scale/)
<a href="https://www.buymeacoffee.com/prusuino"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="20"></a>

A Home Assistant custom integration that brings the **weather cameras of MeteoSwiss** and **webcams of your own** to your dashboard, with a card made for wide panoramas.

Is there fog in the valley and sun on the pass? Is it snowing up there already? One look at the camera answers it.

## Highlights

- **36 weather cameras of MeteoSwiss** all over Switzerland, from the Jura to the Engadine, with a new picture every ten minutes, day and night
- **The nearest first**: the list is sorted by the distance to your home
- **Webcams of your own**: any webcam that offers its current picture under a fixed address
- **A card for panoramas**: drag the picture from end to end, tap it for full screen
- **Light on data**: a picture is read only when somebody looks at it, and Home Assistant scales it to the size of the card
- **No key, no account**; interface in German, English, French and Italian

![Four weather cameras of MeteoSwiss on a dashboard: Goldau, Flüela, Grimsel and La Dôle, each with its source and the time of the picture](docs/dashboard.png)

*Pictures: Source: MeteoSwiss*

[![Open in Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=prusuino&repository=ha_swiss_webcams&category=integration)

## Background

MeteoSwiss runs a network of about 35 cameras along the main flight paths of Switzerland, set up to watch the weather over valleys and passes. It publishes the list of these cameras, with a link to the current picture of each, as [open data of the Swiss Confederation](https://opendata.swiss/en/dataset/wetterkameras). This integration reads that list.

Cameras at the moment: Bivio, Brugnasco, Casaccia, Cevio, Château-d'Oex, Disentis, Eich, Etziken, Evolène, Flüela, Frauenfeld, Frienisberg, Goldau, Grimsel, Gütsch (Andermatt), Heiligenschwendi, Kaiserstuhl, La Dôle, Landquart, Leibstadt, Mont-Pèlerin, Montagnola, Murg, Murtel, Novazzano, Olivone, Piz Corvatsch, Ravoire, Roche d'Or, Rosswald, Schaffhausen, Splügen pass, St. Chrischona, Torrent, Yverdon-les-Bains and Zurich (Fluntern).

## What it provides

One device with one `camera` entity per webcam. The entity takes its name from the place, for example `camera.grimsel_hospiz`.

| Attribute | Meaning |
|---|---|
| `picture_time` | When the server received the picture. Empty until somebody has looked at the camera, and for servers that give no time. |
| `view` | How the card shows the picture: `image`, `panorama` or `panorama_360` |
| `attribution` | The source, "Source: MeteoSwiss" in the language of your system, or what you entered for a webcam of your own |
| `station_id`, `altitude` | Short name and altitude in metres (weather cameras only) |

The time printed into the pictures of MeteoSwiss is UTC, one hour behind Swiss time in winter and two in summer.

## Installation

### Home Assistant Marketplace (recommended)

1. Open **Settings → Marketplace** (Home Assistant 2026.11 or newer; on older versions open **HACS**), search for **"Swiss Webcams"** and download it — or use the button, which opens the integration directly in your Marketplace:

   [![Open in Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=prusuino&repository=ha_swiss_webcams&category=integration)

2. Restart Home Assistant.

The integration is listed in the Marketplace default catalog, so no custom repository is needed.

### Manual

1. Copy the folder `custom_components/swiss_webcams` into the `config/custom_components/` directory of Home Assistant.
2. Restart Home Assistant.

## Setup

Go to **Settings → Devices & services → Add integration**, search for **Swiss Webcams** and choose:

**Weather cameras of MeteoSwiss.** Pick one or more cameras. The distance is measured from the home location in Home Assistant.

**Webcam of your own.** Repeat it for every webcam.

| Field | Meaning |
|---|---|
| Address of the picture | Leads to the picture itself (JPEG, PNG, GIF or WebP), not to a web page or a video stream. In most browsers a right click on the picture → *Copy image address* gives it. It has to stay the same when the picture changes. |
| Name | Name of the camera |
| Kind of picture | *Ordinary picture* is shown whole. *Panorama* can be dragged from end to end. *360° panorama* goes all around. |
| New picture every | How often the owner publishes a new picture, 60 seconds or more. It is not asked for more often than that. |
| Source | Shown with the picture, for example the name of the owner |

> **Please respect the owner of the webcam.** Pictures belong to whoever runs the camera, and some owners do not allow their use elsewhere. Whether you may show a webcam at home is between you and its owner. This integration ships no list of other people's webcams for that reason.

To change the selection or a webcam later, open the menu (⋮) of the entry and choose **Reconfigure**. Cameras you keep stay as they are, cameras you drop are removed with their device.

## The card

The integration serves the card, but adding it to your dashboards is left to you, because that list is part of your configuration. It is a one-time step:

**Settings → Dashboards → ⋮ (top right) → Resources → + Add resource**

| Field | Value |
|---|---|
| URL | `/swiss_webcams_files/swiss-webcam-card.js` |
| Resource type | JavaScript module |

Then reload the page. *Resources* is only shown while **Advanced mode** is on in your user profile. The card is then in the card picker as *Swiss Webcam Card*, with a visual editor:

```yaml
type: custom:swiss-webcam-card
entity: camera.grimsel_hospiz
```

| Option | Default | Meaning |
|---|---|---|
| `entity` | required | A camera entity. Cameras of other integrations work too. |
| `name` | name of the camera | Label on the picture |
| `view` | what the camera says | `image`, `panorama` or `panorama_360` |
| `aspect_ratio` | `16:9` | Shape of the card, for example `21:9` |
| `refresh` | `120` | Seconds between two looks for a new picture |

Drag the picture or use the arrows and the arrow keys. A tap opens it full screen; another tap, the cross, Escape or the back button closes it.

### A dashboard of its own

With the resource in place, a dashboard with one card per webcam takes one step: **Settings → Dashboards → + Add dashboard** and pick *Swiss Webcams*, or enter this in the raw configuration editor of a new dashboard:

```yaml
strategy:
  type: custom:swiss-webcams
views: []
```

It follows your setup: a webcam you add is there on the next load. The options `title` and `max_columns` are understood. The same strategy also fills a single view of a dashboard you already have.

## Examples

**The picture on your phone every morning:**

```yaml
triggers:
  - trigger: time
    at: "07:00:00"
actions:
  - action: notify.mobile_app_your_phone
    data:
      message: Good morning
      data:
        image: /api/camera_proxy/camera.grimsel_hospiz
```

**One picture a day, for a time lapse** (the folder has to be listed under `allowlist_external_dirs`):

```yaml
triggers:
  - trigger: time
    at: "12:00:00"
actions:
  - action: camera.snapshot
    target:
      entity_id: camera.grimsel_hospiz
    data:
      filename: "/media/webcam/{{ now().strftime('%Y-%m-%d') }}.jpg"
```

## How the data is updated

- **The list of weather cameras** is read twice a day. It is renewed every night.
- **A picture** is read when somebody looks at the camera: on a dashboard, in a notification, with a snapshot. It is kept until the next one can be there, so ten dashboards cost as much as one, and dropped from memory half an hour after the last look. A picture of a weather camera is about 2 MB, one that has not changed costs nothing.
- **A camera that fails** turns unavailable and is asked again every five minutes until it answers.

## Known limitations

- Single pictures only, no video and no archive.
- Because nobody asks for a picture while nobody is looking, a webcam that breaks down is noticed the next time somebody looks at it.
- The weather cameras stand where aviation needs them. For many places the nearest one shows other weather than your window.
- A webcam whose address changes with every picture cannot be added.
- The panorama of a weather camera is up to 13 000 pixels wide. If Home Assistant cannot scale pictures on your system, the browser gets the full size.

## Troubleshooting

- **The card is "not found".** The resource is missing, see [The card](https://github.com/prusuino/ha_swiss_webcams#the-card). Reload the page after adding it.
- **"The address answers, but not with a picture."** The address leads to a web page. Use the address of the picture itself.
- **A camera is unavailable.** Its server does not answer or answers with something else. The log names the reason once.
- **A repair notice says that a weather camera is gone.** MeteoSwiss no longer lists it. Remove it with **Reconfigure**, or wait: the notice goes away if the camera comes back.
- **Something else.** Open an [issue](https://github.com/prusuino/ha_swiss_webcams/issues) with the **Download diagnostics** file of the entry. Address, name and source of your own webcams are hidden in it.

## Removal

1. **Settings → Devices & services → Swiss Webcams**, open the menu (⋮) of each entry and choose **Delete**.
2. Delete the resource and, if you made one, the dashboard under **Settings → Dashboards**.
3. Remove the integration in the **Marketplace** (or HACS), or delete `custom_components/swiss_webcams`, and restart Home Assistant.

## Quality scale

The integration declares **Platinum** on the [Home Assistant integration quality scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/). The tier is self-assessed, as it is for every custom integration; the status of each rule is in `custom_components/swiss_webcams/quality_scale.yaml`. The tests cover more than 95 % of the code, and mypy checks it in strict mode on every push.

## Data source and hosts

**Weather cameras: Source: MeteoSwiss.** The list is the dataset *Weather cameras* on `data.geo.admin.ch`. MeteoSwiss has the pictures hosted at `backend.roundshot.com`; the list links them there. The source is an attribute of every camera and stands on the card. Please leave it visible.

Pictures go from the camera's host straight to your Home Assistant. Nothing is stored elsewhere or passed on, and your location never leaves your system. Webcams of your own are read from the address you entered.

## Disclaimer

This is an unofficial, non-commercial project. It is not affiliated with or endorsed by MeteoSwiss or any operator of a webcam. It comes **as is, without any warranty**: pictures can be missing, late or wrong. Do not use them for decisions about safety, in the mountains or in the air.

## License

Source code: MIT, see [LICENSE](https://github.com/prusuino/ha_swiss_webcams/blob/main/LICENSE). The pictures belong to their owners.

## Related integrations

More Home Assistant integrations from the same author:

- [Swiss Waters](https://github.com/prusuino/ha_swiss_waters) — water temperature, level, discharge and flood danger of Swiss rivers and lakes
- [Swiss Public Alerts](https://github.com/prusuino/ha_swiss_public_alerts) — official Alertswiss warnings for your location
- [Swiss Earthquakes](https://github.com/prusuino/ha_swiss_earthquakes) — recent earthquakes from the Swiss Seismological Service on a map
- [Swiss Avalanche Bulletin](https://github.com/prusuino/ha_swiss_avalanche_bulletin) — SLF avalanche danger for your region
- [Swiss Electricity Price](https://github.com/prusuino/ha_swiss_electricity_price) — official ElCom electricity tariffs for your municipality
- [Swiss Solar Reference Price](https://github.com/prusuino/ha_swiss_solar_reference_price) — Swiss solar feed-in reference market price
- [Swiss Charging Stations](https://github.com/prusuino/ha_swiss_charging_stations) — real-time availability and prices of public EV charging stations in Switzerland
- [Swiss Public Transport](https://github.com/prusuino/ha_swiss_transport) — departure boards and connections for Swiss public transport
- [Swiss Parking](https://github.com/prusuino/ha_swiss_parking) — real-time parking availability in Swiss cities
- [Austrian Charging Stations](https://github.com/prusuino/ha_austrian_charging_stations) — real-time availability of public EV charging stations in Austria
- [Innoxel Master 3](https://github.com/prusuino/ha_innoxel_master3) — local control for INNOXEL building automation
- [Swiss Hail Protection](https://github.com/prusuino/ha_swiss_hail_protection) — Swiss hail warnings for your blinds: the official VKF hail-protection signal or the MeteoSwiss hail radar around your location
- [Swiss Lottery](https://github.com/prusuino/ha_swiss_lottery) — the latest Swiss Lotto, EuroMillions and EuroDreams draws from Swisslos, your tickets checked against every draw, with a dashboard card
- [Swiss Meteo](https://github.com/prusuino/ha_swiss_meteo) — MeteoSwiss open data: local forecast, live station values, official warnings, pollen, radar, station history and dashboard cards
- [Swiss Solar Forecast](https://github.com/prusuino/ha_swiss_solar_forecast) — PV production forecast from the MeteoSwiss local forecast and the Sonnendach solar cadastre
- [Marstek Venus Surplus Control](https://github.com/prusuino/ha_venus_surplus_control) — runs a Marstek Venus battery from PV surplus, also next to an inverter battery
- [Swiss Shared Mobility](https://github.com/prusuino/ha_swiss_shared_mobility) — shared bikes, e-scooters and cars available near you in Switzerland
- [RD30 Digital Interface](https://github.com/prusuino/ha_rd30) — 30 contact inputs of an AK MODUL-BUS RD30 over a serial device server

## Support

If you find this integration useful, you can support its development:

<a href="https://www.buymeacoffee.com/prusuino"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="41"></a>
