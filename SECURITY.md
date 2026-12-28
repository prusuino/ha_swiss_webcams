# Security Policy

## Supported Versions

Only the latest release is supported. Please update to the latest version before reporting an issue.

## Reporting a Vulnerability

This integration only reads pictures and one public list. It has no write access to any external system. It talks to these hosts:

- `data.geo.admin.ch`, run by the Swiss federal administration: the list of the MeteoSwiss weather cameras, twice a day while weather cameras are set up.
- `backend.roundshot.com` and the storage hosts it leads to (`storage2.roundshot.com` and others): the pictures of these cameras. MeteoSwiss has them hosted there, and its list links them.
- the address of every webcam you enter yourself.

The distance to your home is worked out on your system; your location is never sent anywhere. The address of a webcam of your own can hold a password or a key. It is stored in Home Assistant, and it appears neither in the log nor in the attributes of the camera nor in the diagnostics file.

Home Assistant fetches the address you enter from its own network, like the *Generic Camera* of Home Assistant does. Only administrators can enter one, and an answer that is not a picture is thrown away.

If you believe you have found a security issue, please report it privately via [GitHub Security Advisories](../../security/advisories/new) rather than opening a public issue.

For anything that is not security-sensitive (bugs, feature requests), please use the regular [Issues](../../issues) tab instead.
