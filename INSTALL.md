# Installing the NOMA Christmas lights in Home Assistant

Hello! This adds the NOMA Christmas lights to Home Assistant so they can
be controlled from the HA app/dashboard instead of only from the NOMA
phone app. It takes about 10 minutes. Nothing about the lights or the
NOMA app changes — the NOMA app will keep working exactly as before.

**Before you start, you need:**

- The zip file `noma-advanced-christmas-v0.1.0.zip` (it comes with this
  note, or you may already have it).
- The **email and password for the NOMA Advanced Christmas app**
  account (the one the lights were set up with).
- The lights/hub plugged in and working in the NOMA app.

---

## Step 1 — Put the integration files into Home Assistant

Home Assistant add-ons like **File Editor**, **Samba share**, or
**Studio Code Server** can all do this. The Samba way is easiest if
it's set up:

1. Unzip `noma-advanced-christmas-v0.1.0.zip` on your computer.
   Inside there is a folder called `custom_components`.
2. Open Home Assistant's config folder (with Samba it's the `config`
   share; in File Editor/Studio Code it's the folder that contains
   `configuration.yaml`).
3. Copy the whole `custom_components` folder into the config folder.
   If there's already a `custom_components` folder there, say yes to
   merging — you're just adding a new folder inside it.
4. Check the result. This file should now exist:

   `config/custom_components/noma_advanced_christmas/manifest.json`

   (Inside `custom_components` there should be a folder named
   `noma_advanced_christmas`, and inside that, files like
   `manifest.json`, `__init__.py`, `light.py`. If instead you see
   `custom_components/custom_components/...`, the folder got copied
   one level too deep — just move the inner one out.)

## Step 2 — Restart Home Assistant

Settings → System → Restart (top right power button on some versions).
Wait until it's fully back up — a minute or two.

## Step 3 — Add the integration

1. Settings → Devices & services → **+ Add integration** (bottom right).
2. Search for **NOMA Advanced Christmas** and click it.
   - If it doesn't appear, the files didn't land in the right place in
     Step 1, or the restart hasn't finished. Recheck Step 1's file
     path, restart once more, and try again.
3. Type the **NOMA app email and password** and submit.
   - "Invalid authentication" means the email/password didn't match
     the NOMA account — double-check it against the phone app login.
   - "Failed to connect" means Home Assistant couldn't reach the
     internet/NOMA cloud at that moment — wait a bit and try again.

## Step 4 — Check the lights

1. Settings → Devices & services → **NOMA Advanced Christmas**.
   You should see the hub (if there is one) and every light/product
   that's set up in the NOMA app, each with the same name it has in
   the app.
2. Click a light and try the controls:
   - On/off switch
   - Brightness slider
   - Colour — pick from **Effects** for the named colours/shows
     (Christmas LightShow, Rainbow Wave, Pure White, etc.)
   - There's also a **Speed** slider on each product's page.
3. Compare with the NOMA app: changing something in Home Assistant
   should change the real light within a few seconds, and changing
   something in the NOMA app should show up in Home Assistant too
   (it can take a few seconds; the on/off state in particular updates
   when the light reports back).

## If something goes wrong

- **A light shows "Unavailable":** check it's online in the NOMA app
  first (hub plugged in, ethernet cable in, light within range of the
  hub). After a power cut the hub and lights can take 2–10 minutes to
  come back on their own.
- **Everything unavailable:** Home Assistant may have lost the cloud
  connection. Wait a few minutes — it reconnects by itself. A restart
  of Home Assistant also forces a fresh connection.
- **Password changed in the NOMA app:** Home Assistant will ask for
  the new password (a "Reconfigure" / re-authentication prompt) —
  enter the new one there.
- **To remove it completely:** Settings → Devices & services → NOMA
  Advanced Christmas → ⋮ → Delete, then delete the
  `config/custom_components/noma_advanced_christmas` folder and
  restart. The lights are untouched and keep working in the NOMA app.

## Please report back

After testing, it helps a lot to note down:

- Did every light/product from the NOMA app show up? Any missing, and
  what are they called in the app?
- Did on/off, brightness, colour/effects and speed all actually work
  on the real lights?
- Anything that looked wrong, was slow, or showed "Unavailable" when
  the light was really on?

Thank you!
