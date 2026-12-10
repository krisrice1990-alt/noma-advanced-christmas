# NOMA Cloud installation and migration

The combined integration is available as a beta release. Review the validation limitations in README before installing.

## New installation

1. Obtain the combined PR branch (or a release after it is merged).
2. For a published release, download `noma-cloud.zip` and extract its contents into `/config/custom_components/noma_advanced_christmas`. The ZIP has `manifest.json` at its root, as required by HACS. When testing a source branch instead, copy its entire `custom_components/noma_advanced_christmas` directory into your configuration's `custom_components` directory. Keep that directory name unchanged.
3. Restart Home Assistant to load the newly installed Python code.
4. Go to Settings → Devices & services → Add integration → **NOMA Cloud**.
5. Choose Advanced Christmas only, NOMA iQ only, or Both services.
6. For both, choose whether to share credentials. If shared, enter one login that works in both apps; otherwise enter the separate Christmas and iQ logins. Both accounts are stored in one integration entry.

## Existing Advanced Christmas installation

Update the integration files in place and restart. Do not delete the existing integration entry. Entries without a provider field are treated as Advanced Christmas, preserving the original account unique ID and existing device/entity identifiers. The visible integration name changes to NOMA Cloud.

## Existing standalone NOMA iQ installation

There is no automatic migration from the standalone `nomaiq` domain. Disable that entry first, add the account through NOMA Cloud's NOMA iQ option, and review entity references in dashboards and automations before removing the old entry. Keep a record of those references first: changing integration domains can result in new entity IDs.

## Reauthentication and offline devices

If credentials are rejected, use the integration's reauthentication prompt for that account. Normal network failures are retried. Unplugged devices may show unavailable; do not delete or re-pair them merely because they are powered off.

After adding hardware, verify each actual control against the device. The iQ suite was validated without a live account; successful automated tests do not establish physical operation.

## Reconfiguring an existing account

Existing entries retain their original service selection. Reconfigure offers the same service/shared/separate choices as new setup, while preserving the entry and entity identifiers. Another entry already using a selected service/account is blocked rather than silently merged. Reauthentication of a separate-login entry asks for each original app account's credentials and keeps the same entry.
