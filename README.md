# NOMA Cloud

![NOMA Cloud](custom_components/noma_advanced_christmas/brand/logo.png)

One Home Assistant integration for **NOMA Advanced Christmas** and **NOMA iQ** app accounts. Choose the product line during setup; add both accounts if you use both apps.

Unofficial community software. NOMA Cloud is the integration name, not a vendor product or a claim of support for every NOMA-branded device.

## Product lines

| App | Connection | Controls |
|---|---|---|
| NOMA Advanced Christmas | REST discovery and AWS IoT MQTT push | Gen 1 Wi-Fi strings and Smart 2.0 hub products: RGB picker, brightness, color presets, shows/effects, animation and speed |
| NOMA iQ | Ayla cloud polling, every 30 seconds | Lights and RGBIC strips, plugs and power bars, AC, humidifiers, dehumidifier, fan, purifier, garage door opener, watering controller and contact/leak sensors |

The iQ implementation includes **29 app-derived model profiles**. Entities appear only when the account reports the matching properties; controls require writable properties. See the [model coverage matrix](docs/model-coverage.md) for exact models and limitations.

**Excluded:** the Tuya-backed smart lock and Smoke/CO Alarm. Use an appropriate Tuya integration for those devices. Grow-light spectrum selection, onboarding, firmware updates, app schedules and cloud automations are not implemented here.

## Install

Requirements: Home Assistant **2026.12 or newer** (the version used for validation), internet access, and devices already configured in their official app.

### HACS

1. Add `https://github.com/krisrice1990-alt/noma-advanced-christmas` as a custom **Integration** repository.
2. Download **NOMA Cloud** and restart Home Assistant.
3. Open **Settings → Devices & services → Add integration → NOMA Cloud**.
4. Choose **NOMA Advanced Christmas** or **NOMA iQ**, then enter the credentials for that app.
5. Repeat for the other product line if needed. The same email can be used for both account families.

The combined version is proposed in the NOMA Cloud pull request; it is not available on the default branch until merged. For manual review/testing, use that PR's branch and copy `custom_components/noma_advanced_christmas` into your Home Assistant configuration's `custom_components` directory. See [installation and migration](INSTALL.md).

## Controls

Advanced Christmas keeps solid colors in the RGB picker and **Color preset** selector. **Effects** contains shows and multicolor themes; **Animation** controls Steady/Glimmer/Chasing, with a separate speed control. RGB is encoded using the app's real command format.

NOMA iQ uses the reported model and properties. RGBIC has separate RGB/white modes and device-reported effects; unavailable effect definitions are not invented. Garage-door commands require a known state before issuing the app's toggle action. Discovery and startup do not change device settings.

## Updating and recovery

Existing Advanced Christmas accounts remain configured, with their entity identifiers preserved. The internal `noma_advanced_christmas` folder/domain intentionally stays unchanged to avoid breaking existing installations; the displayed name is NOMA Cloud.

A standalone NOMA iQ integration is a different integration domain. Migration is **manual**, not an automatic registry conversion: disable the old iQ entry, add its account to NOMA Cloud, and check dashboards/automations before removing the old installation. Do not run both against the same account during migration.

Christmas MQTT retries recover from initial connection failures and renew temporary credentials without discarding a working connection first. iQ refreshes expired sessions with serialized renewal and retries one unauthorized request. Rejected credentials start Home Assistant's reauthentication flow. Network failures remain retryable; devices are not optimistically marked changed by a dispatched command.

## Validation status

The Advanced Christmas code includes the previously tested RGB and reconnection work. The combined provider flow and iQ code have automated offline tests against Home Assistant 2026.12.1. **No NOMA iQ account or physical iQ device was available.** Model coverage is software implementation evidence, not hardware certification. This combined beta has not been installed on Jean's Home Assistant.

Run the offline suite on a development machine:

```sh
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements-test.txt
.venv/bin/python -m pytest -q
```

## Privacy and attribution

App credentials are stored by Home Assistant in its config entry. Diagnostics redact Christmas credentials and mask device addresses; iQ diagnostics report model/availability/property names without property values or account credentials. Do not post authentication material in issues.

See [attribution and interoperability evidence](docs/attribution.md), the [RGB protocol verification](RGB-VERIFICATION.md), and [GPL-3.0](LICENSE). NOMA branding belongs to its owners. The project is not affiliated with Canadian Tire, NOMA or Gemmy.
