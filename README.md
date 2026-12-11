<div align="center">

<img src="custom_components/noma_connect/brand/logo.png" alt="NOMA Connect" width="520">

[![Marketplace Custom](https://img.shields.io/badge/MARKETPLACE-CUSTOM-41BDF5?style=for-the-badge&logo=home-assistant&logoColor=white&labelColor=555555)](https://www.home-assistant.io/integrations/marketplace/)
[![Latest release](https://img.shields.io/github/v/release/krisrice1990-alt/noma-cloud?include_prereleases&style=for-the-badge&logo=github&logoColor=white&label=RELEASE&labelColor=555555&color=22C55E)](https://github.com/krisrice1990-alt/noma-cloud/releases)
[![Downloads](https://img.shields.io/github/downloads/krisrice1990-alt/noma-cloud/total?style=for-the-badge&logo=github&logoColor=white&label=DOWNLOADS&labelColor=555555&color=8A2BE2)](https://github.com/krisrice1990-alt/noma-cloud/releases)

</div>

## What It Does

NOMA Connect brings NOMA Advanced Christmas and NOMA iQ devices into Home Assistant.
Choose **Advanced Christmas only**, **NOMA iQ only**, or **Both services**.
For both services, choose one shared login or enter separate app logins.
Both accounts can live in one Home Assistant integration entry, with independent
sessions and credentials for each service.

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
- Explicit service selection: connect Christmas, iQ, or both.
- Optional shared credentials, or two separately validated app logins in one entry.
- A single-service selection never signs into the unselected service.
- Temporary service outages retry in the background without unloading the other service.
- Automatic MQTT recovery and serialized iQ session renewal.
- An **Online** diagnostic binary sensor on each Advanced Christmas hub.
  It checks the vendor cloud's lightweight online list every 30 seconds, and
  becomes unavailable if the integration loses its reliable cloud connection.
  A broker connection alone does not make the hub online. Full device discovery
  stays on its existing five-minute interval; the hub check sends no light-control
  commands. Cloud-side reporting delays can still add latency.
- Existing Advanced Christmas account and entity identifiers preserved.
- No device-control writes during discovery, startup or reload.

See [model coverage](docs/model-coverage.md) for individual iQ models and limits.
Grow-light spectrum selection, pairing, firmware updates, app schedules and cloud
automations are not implemented.

## Requirements

- Home Assistant 2026.12 or newer; validated against 2026.12.1.
- A NOMA Advanced Christmas or NOMA iQ app account.
- Devices already added to the corresponding official app.
- Internet access for initial setup, cloud discovery refreshes, cloud fallback, and replacement iQ LAN keys. Known devices can start locally using private cached discovery data.

## Installation

### Marketplace

[![Open your Home Assistant instance and add this repository to the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=krisrice1990-alt&repository=noma-cloud&category=integration)

1. Open **Settings > Marketplace** in Home Assistant.
2. Select **Add from link** and enter
   `https://github.com/krisrice1990-alt/noma-cloud`.
3. Select **Add**. If a content type is requested, choose **Integration**.
4. Open **NOMA Connect** and select **Install**. Connect GitHub if the Marketplace
   requests it for this custom repository.
5. Follow the integration setup flow after installation. If Home Assistant asks
   for a restart, restart first, then select **NOMA Connect** under
   **Settings > Devices & services > Add integration**.

The Marketplace downloads the published `noma-connect.zip` release asset, so its
downloads are included in GitHub's release download count.

### Pre-releases

The combined integration is currently available as a beta. To see beta versions,
open its repository device under **Settings > Devices & services > Marketplace**,
enable the disabled diagnostic **Pre-release** entity, then turn its switch on.
The Marketplace will then offer prereleases for NOMA Connect.

### Manual

Download **noma-connect.zip** from [Releases](https://github.com/krisrice1990-alt/noma-cloud/releases).
Extract its contents into:

```text
/config/custom_components/noma_connect
```

`manifest.json` should be directly inside that directory. Restart Home Assistant,
then add **NOMA Connect** from **Settings > Devices & services > Add integration**.

## Setup

Both families automatically try LAN control first and use cloud fallback when needed. Network overrides are available through **Configure → Local control**. See [Local control](docs/local-control.md) for setup, private cached startup, and experimental status.

1. Select **Advanced Christmas only**, **NOMA iQ only**, or **Both services**.
2. For one service, enter that app account's email and password.
3. For both services, choose whether the two accounts share the same email and
   password. Shared credentials are entered once and must authenticate with
   both selected services.
4. If the accounts use different emails or passwords, turn off the shared-login
   option. Enter the **Advanced Christmas login**, then the **NOMA iQ login**.
   Each login is validated separately before the single combined entry is saved.

If one service rejects shared credentials, setup identifies that service rather
than silently leaving it out. Choose separate logins or connect only the service
you use. After setup, a temporary outage on one service retries with backoff while
the other stays connected.

Existing entries retain their original service selection and entity IDs.
**Configure** offers the same service and credential choices. Duplicate
service/account entries are blocked; existing separate entries are not silently
merged or removed.

### Advanced Christmas Controls

Use the RGB picker for a color, **Color preset** for named solid colors and
whites, **Effects** for shows and multicolor themes, **Animation** for the app's
Steady/Glimmer/Chasing modes, and **Speed** for animation speed.

### NOMA iQ Controls

Entities follow each device's reported capabilities. RGBIC uses separate RGB and
white modes and the effects actually reported by the device. Garage-door commands
require a known current state before issuing the app's toggle command.

## Updating

Update through the Marketplace and restart Home Assistant when prompted. Existing Advanced
Christmas entries do not need to be removed or added again. The internal folder
and domain stay `noma_connect` to preserve existing installations.

Standalone `nomaiq` installations require manual migration: disable the old entry,
add its account through NOMA Connect, and check dashboards and automations before
removing the old installation. Automatic entity-registry migration is not provided.
See [installation and migration](INSTALL.md).

## Troubleshooting

**Sign-in fails**

Confirm the credentials work in each selected app. If both apps use different
passwords, choose separate logins. Matching email addresses do not create a shared
vendor account. Use Home Assistant's reauthentication prompt if a password changed.

**A device is unavailable**

Check that it is powered and available in its official app. Network failures are
retried; unplugged devices do not need to be deleted or paired again.

**An iQ control is missing**

Check [model coverage](docs/model-coverage.md). Controls require matching reported
properties, and not every function in the official app is implemented.

## Credits And Attribution

NOMA Connect builds on [the original NOMA Advanced Christmas integration](https://github.com/krisrice1990-alt/noma-cloud/tree/d2c9097) and the NOMA iQ work shared by the community. Thanks to the original authors and contributors for making their implementations available.

| Project / contributor | Contribution or reference used |
| --- | --- |
| [mnfjorge/hacs-nomaiq](https://github.com/mnfjorge/hacs-nomaiq) | Base for the iQ integration, including its original garage-door and light support. |
| [tszulc/hacs-nomaiq](https://github.com/tszulc/hacs-nomaiq) | Device snapshots, coordinator structure, and humidity-device patterns consulted and adapted for the iQ backend. |
| [bains9/hacs-nomaiq](https://github.com/bains9/hacs-nomaiq) | Reference for ceiling-fan controls, fan-light white-temperature indices, and paired watering-zone switches. |
| [infovirtuel/hacs-nomaiq](https://github.com/infovirtuel/hacs-nomaiq) | Color-light implementation reference. NOMA Connect's RGB encoding was checked independently against the app. |
| [lyntoo/ha-noma-iq](https://github.com/lyntoo/ha-noma-iq) | Reference for air-conditioner models, operating modes, and fan-speed mappings. |
| [williamcadev/hacs-nomaiq](https://github.com/williamcadev/hacs-nomaiq) and [upstream PR #5](https://github.com/mnfjorge/hacs-nomaiq/pull/5) | Reference for door/window contact state and battery properties. |
| [goofee76/hacs-nomaiq](https://github.com/goofee76/hacs-nomaiq) | Dehumidifier implementation consulted to corroborate property mappings. |
| [gravyflex/noma-iq-homeassistant](https://github.com/gravyflex/noma-iq-homeassistant) | Dehumidifier controls, modes, and alarm-property reference. |
| [M-underscore-at/hacs-nomaiq](https://github.com/M-underscore-at/hacs-nomaiq) | Additional humidifier, dehumidifier, and property-driven switch implementation reviewed during the model audit. |
| [rewardone/ayla-iot-unofficial](https://github.com/rewardone/ayla-iot-unofficial) | Ayla cloud client library used by NOMA Connect's iQ backend. |

A reference credit does not mean every feature or implementation from that project
was copied. The original iQ base is GPL-3.0; this repository includes the
[GPL-3.0 license](LICENSE). See [detailed attribution and inspected commits](docs/attribution.md)
for provenance, and [brand artwork sources](custom_components/noma_connect/brand/SOURCE.md)
for the logo. Vendor apps were studied for interoperability; their proprietary
source code and APKs are not distributed in this repository.

## Support

[Report an issue](https://github.com/krisrice1990-alt/noma-cloud/issues) with your
Home Assistant version, product line, device model and steps to reproduce the
problem. Never include passwords, tokens or account credentials.

The offline test suite covers reconnects, session renewal, provider selection,
reloads, RGB/RGBIC behavior and command validation. Physical iQ operation remains
unverified. See [attribution](docs/attribution.md) and [GPL-3.0](LICENSE).
NOMA trademarks belong to their owners; this project is not affiliated with NOMA,
Canadian Tire or Gemmy.

## NOMA Connect rename

The integration domain and manual-install folder are now noma_connect. This is a
full rename from the previous noma_advanced_christmas domain. Existing test
installations require a one-time configuration/entity migration before installing
the renamed build. Repository links continue to use the current noma-cloud URL
until the repository owner renames it.
