<div align="center">

<img src="custom_components/noma_advanced_christmas/brand/logo.png" alt="NOMA Cloud" width="520">

[![HACS Custom](https://img.shields.io/badge/HACS-CUSTOM-41BDF5?style=for-the-badge&logo=home-assistant&logoColor=white&labelColor=555555)](https://github.com/hacs/integration)
[![Home Assistant Custom Integration](https://img.shields.io/badge/HOME%20ASSISTANT-CUSTOM%20INTEGRATION-41BDF5?style=for-the-badge&logo=home-assistant&logoColor=white&labelColor=555555)](https://www.home-assistant.io/)
[![Latest release](https://img.shields.io/github/v/release/krisrice1990-alt/noma-cloud?include_prereleases&style=for-the-badge&logo=github&logoColor=white&label=RELEASE&labelColor=555555&color=22C55E)](https://github.com/krisrice1990-alt/noma-cloud/releases)
[![Downloads](https://img.shields.io/github/downloads/krisrice1990-alt/noma-cloud/total?style=for-the-badge&logo=github&logoColor=white&label=DOWNLOADS&labelColor=555555&color=8A2BE2)](https://github.com/krisrice1990-alt/noma-cloud/releases)

</div>

## What It Does

NOMA Cloud brings NOMA Advanced Christmas and NOMA iQ devices into Home Assistant.
Enter your email and password once. NOMA Cloud checks both services and connects
whichever accounts accept those credentials, within one Home Assistant entry.
The services still have independent sessions; an account must exist on each
service for its devices to be discovered.

Advanced Christmas uses the app's cloud service for discovery and live MQTT
updates. NOMA iQ uses the Ayla cloud service and refreshes device state every
30 seconds. Devices stay paired with their existing apps.

> [!IMPORTANT]
> This is an unofficial cloud integration. The combined version is a beta with
> 29 app-derived iQ model profiles; no live iQ account or devices were available
> for validation. The Tuya-backed smart lock and Smoke/CO Alarm are excluded.

## Features

- Advanced Christmas Gen 1 Wi-Fi strings and Smart 2.0 hub products.
- RGB color picker and brightness control using the app's command format.
- Separate color presets, shows/effects, animation modes and animation speed.
- iQ lights, RGBIC strips, plugs, power bars, air conditioners, humidifiers,
  dehumidifier, fan, air purifier, garage door opener, watering controller,
  and door/window and leak sensors.
- Controls created from the device's reported model and properties; write
  controls require properties the cloud reports as writable.
- One login form and one entry for both services when they share credentials.
- Independent sessions: an absent account does not block the service that works.
- Temporary service outages retry in the background without unloading the other service.
- Automatic MQTT recovery and serialized iQ session renewal.
- Existing Advanced Christmas account and entity identifiers preserved.
- No device-control writes during discovery, startup or reload.

See [model coverage](docs/model-coverage.md) for individual iQ models and limits.
Grow-light spectrum selection, pairing, firmware updates, app schedules and cloud
automations are not implemented.

## Requirements

- Home Assistant 2026.12 or newer; validated against 2026.12.1.
- A NOMA Advanced Christmas or NOMA iQ app account.
- Devices already added to the corresponding official app.
- Internet access from Home Assistant.

## Installation

### HACS

[![Open your Home Assistant instance and add this repository to HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=krisrice1990-alt&repository=noma-cloud&category=integration)

1. Open **HACS** in Home Assistant.
2. Add `https://github.com/krisrice1990-alt/noma-cloud` as a custom repository
   in the **Integration** category.
3. Download **NOMA Cloud** and restart Home Assistant when HACS asks.
4. Go to **Settings > Devices & services > Add integration** and select
   **NOMA Cloud**.

HACS downloads the published `noma-cloud.zip` release asset, so its downloads
are included in GitHub's release download count.

### Manual

Download **noma-cloud.zip** from [Releases](https://github.com/krisrice1990-alt/noma-cloud/releases).
Extract its contents into:

```text
/config/custom_components/noma_advanced_christmas
```

`manifest.json` should be directly inside that directory. Restart Home Assistant,
then add **NOMA Cloud** from **Settings > Devices & services > Add integration**.

The combined integration is available as a beta release. Enable prerelease
versions for this repository in HACS to select a beta.

## Setup

1. Enter your NOMA email and password once.
2. NOMA Cloud checks Advanced Christmas and NOMA iQ and discovers devices from
   each service that accepts those credentials.
3. If only one account exists, that service works normally. A temporary outage
   on the other service is retried with backoff; rejected credentials are not
   repeatedly retried in the background.

If the apps use different credentials, enable **Advanced options** in the Add
integration dialog and select a specific service under **Account services**.
Add the other service with its own credentials.

Existing single-service entries stay unchanged after updating. To opt an existing
entry into automatic discovery, use **Reconfigure** and re-enter the password.
Existing entity IDs are preserved. Do not convert an entry while another entry
already connects the same service/account.

### Advanced Christmas Controls

Use the RGB picker for a color, **Color preset** for named solid colors and
whites, **Effects** for shows and multicolor themes, **Animation** for the app's
Steady/Glimmer/Chasing modes, and **Speed** for animation speed.

### NOMA iQ Controls

Entities follow each device's reported capabilities. RGBIC uses separate RGB and
white modes and the effects actually reported by the device. Garage-door commands
require a known current state before issuing the app's toggle command.

## Updating

Update through HACS and restart Home Assistant when prompted. Existing Advanced
Christmas entries do not need to be removed or added again. The internal folder
and domain stay `noma_advanced_christmas` to preserve existing installations.

Standalone `nomaiq` installations require manual migration: disable the old entry,
add its account through NOMA Cloud, and check dashboards and automations before
removing the old installation. Automatic entity-registry migration is not provided.
See [installation and migration](INSTALL.md).

## Troubleshooting

**Sign-in fails**

Confirm the credentials work in at least one official app. Matching email
addresses do not create a shared vendor account. Use Home Assistant's
reauthentication prompt if the password changed.

**A device is unavailable**

Check that it is powered and available in its official app. Network failures are
retried; unplugged devices do not need to be deleted or paired again.

**An iQ control is missing**

Check [model coverage](docs/model-coverage.md). Controls require matching reported
properties, and not every function in the official app is implemented.

## Support

[Report an issue](https://github.com/krisrice1990-alt/noma-cloud/issues) with your
Home Assistant version, product line, device model and steps to reproduce the
problem. Never include passwords, tokens or account credentials.

The offline test suite covers reconnects, session renewal, provider selection,
reloads, RGB/RGBIC behavior and command validation. Physical iQ operation remains
unverified. See [attribution](docs/attribution.md) and [GPL-3.0](LICENSE).
NOMA trademarks belong to their owners; this project is not affiliated with NOMA,
Canadian Tire or Gemmy.
