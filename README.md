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

- One **light** entity per light/product: on/off, brightness, colour,
  and the app's 44 programmes as HA effects (Christmas LightShow,
  Rainbow Wave, Frozen Fire, Red, Warm White, Halloween, …) — the
  programme list and the byte sent for each one are the app's own.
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

1. Download `noma-advanced-christmas-v0.2.0.zip` and unzip it.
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
- **Per-bulb / DIY colours** from the app are not supported yet.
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
