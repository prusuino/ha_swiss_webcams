# Changelog

## 1.0.3 — 2027-01-01

- **Fixed: a slow picture never arrived.** A download that took longer than Home Assistant waits for a camera picture was broken off and started anew with every request, so the card stayed empty. The download now runs to its end and the picture is there at the next request; a camera whose picture cannot be fetched in time becomes unavailable.

## 1.0.2 — 2026-12-30

- Swiss Webcams is now in the default catalog of the Home Assistant Marketplace: search for it there, no custom repository needed. The README says so. The integration itself is unchanged.

## 1.0.1 — 2026-12-28

- The two logos have the size Home Assistant asks for (256 pixels high). Nothing else changes.

## 1.0.0 — 2026-12-28

First public version.

- **The weather cameras of MeteoSwiss**: 36 panorama cameras all over Switzerland, picked from a list with the nearest first. A new picture every ten minutes.
- **Webcams of your own**: any webcam that offers its current picture under a fixed address, with the refresh interval and the source you enter.
- **A dashboard card** for panoramas to drag, with full screen, and a dashboard strategy with one card per webcam.
- A picture is only read when somebody looks at it.
