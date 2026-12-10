# NOMA Advanced Christmas — Home Assistant integration

Control **Gemmy NOMA Advanced Christmas** lights from Home Assistant:

- **Gen 1** Voice Command string lights (direct Wi-Fi, no hub)
- **Gen 2 / Smart 2.0** products through the NOMA Advanced Smart 2.0 Hub
  (string lights, wireform snowman / reindeer, Airblown inflatable trio,
  and every other product type the app supports)

This is an unofficial, community integration. It works by talking to the
same cloud service, in the same way, as the official NOMA Advanced
Christmas app — because that is the only way these products can be
controlled. It was built from a careful study of the official app
(v4.2.2).

## What you get

- One **light** entity per product: on/off, brightness, exact RGB color,
  and shows/multicolor themes as HA effects (Christmas LightShow,
  Rainbow Wave, Frozen Fire, Halloween, …).
- A **Color preset** selector for the app's named solid colors and whites.
  These are no longer duplicated in the effect menu.
- One **animation** select entity per product (Steady / Glimmer /
  Chasing, the app's separate animation-mode choice).
- One **speed** number entity per product (animation speed).
- Hubs appear as devices in Home Assistant, with their products
  attached under them. Gen 1 lights appear as their own devices.
- State updates arrive by push from the cloud, with a slow background
  refresh (every 5 minutes) as a safety net. If the cloud reports a
  product offline, or the cloud connection drops, the entity honestly
  shows as unavailable instead of pretending.

## Requirements

- Home Assistant 2024.8 or newer (developed against current HA).
- A working NOMA Advanced Christmas **app account** (email + password),
  with your lights/hub already set up in the official app.
- Internet access from Home Assistant. **This is a cloud integration:**
  if Gemmy/Echo's cloud service ever shuts down, the app and this
  integration stop working together. There is no local control — the
  products do not offer any.

## Install

### Manual copy (used for the first test installs)

1. Download `noma-advanced-christmas-v0.3.0.zip` and unzip it.
2. Copy the `custom_components` folder into your Home Assistant
   **config** folder, merging with the `custom_components` folder that
   may already be there. You should end up with
   `config/custom_components/noma_advanced_christmas/manifest.json`.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration**, search
   for **NOMA Advanced Christmas**, and sign in with your app email and
   password.

### HACS (custom repository)

1. In HACS, open the ⋮ menu → **Custom repositories**.
2. Add this repository's URL, category **Integration**, then download
   **NOMA Advanced Christmas**.
3. Restart Home Assistant and add the integration as above.

## Notes and limits (v0.2.0)

- **Colour:** the app sets solid colours by programme, so picking an
  exact RGB colour in HA picks the nearest solid-colour programme.
  The 44 named programmes under **Effects** are exact: each one sends
  the same programme byte the app sends for it.
- The RGB picker sets the whole product to one exact color using the app's
  palette commands. Editing individual bulbs or saved DIY shows is not exposed.
- **Timers** set inside the app keep working; HA timers/automations can
  be used as well.
- **Airblown** products get the standard light controls; music
  playing/song/volume show as entity attributes when reported.
- Your account password is stored only in Home Assistant's config
  entry, the same as any other cloud integration. It is never sent
  anywhere except to NOMA's own login service.
- Device MAC addresses are treated as private in diagnostics and logs:
  on this system, knowing a MAC is most of what is needed to control a
  light, so diagnostics mask them.

## Support

This integration is not affiliated with Gemmy Industries, Canadian
Tire, or NOMA. Product names are trademarks of their owners.

## Recovery and branding (0.2.1)

- MQTT startup failures and disconnected sessions retry every 60 seconds.
- Credential-fetch, socket and TLS failures leave the renewal/recovery task running.
- Unloading waits for an in-progress connection attempt and then closes it.
- Failed MQTT publishes raise an error without committing optimistic state;
  successfully queued QoS 0 messages are not proof of physical execution.
- Official NOMA Advanced Christmas app artwork is bundled locally.
  Local integration brand images require Home Assistant 2026.3 or newer.

Offline regression tests (requires aiohttp and paho-mqtt):

```sh
python3 tests/test_codec.py
python3 tests/test_recovery.py
```

## Colors, effects and animation (0.3.0)

- **RGB picker:** sends the selected red, green and blue values exactly,
  without snapping to a named color. All bulbs receive the same RGB.
- **Color preset:** the app's 21 native solid-color and white presets.
- **Effect:** the 23 built-in shows/multicolor themes, plus **Solid color**
  to leave a show and return to the last color chosen in HA during this session
  (pure white if no previous color is known). Native white presets are restored
  through the preset command rather than approximated with RGB.
- **Animation:** Steady / Glimmer / Chasing. Like the app, this control is
  unavailable during the five self-contained LightShow programs.
- **Speed:** available for animated colors/themes and the built-in shows;
  unavailable in Steady mode where changing it has no visible effect.

RGB selection preserves the chosen color animation, except when leaving a
self-contained LightShow, where it starts steady. Custom-color animation/speed
use the app's separate commands rather than sending a preset program byte.
When an automation supplies RGB and an effect together, RGB takes precedence.
Existing effect service calls using a named color remain accepted for compatibility,
but color names are no longer offered in the effect menu.

Protocol verification is documented in [RGB-VERIFICATION.md](RGB-VERIFICATION.md).
For all tests, create a Python 3.14 virtual environment and install the test requirements:

```sh
python -m pip install -r requirements-test.txt
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests
```

The APK and decompiled app are private audit artifacts, not part of this package.
