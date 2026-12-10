# NOMA Advanced Christmas 0.2.1 verification

Changes: startup recovery, credential-renewal recovery, failed-publish reporting, and local official brand artwork.

## Automated checks
- 18 tests passed, with 12 additional passing unittest subtests, on the development server.
- The 12 recovery/command tests and 6 existing codec tests also passed inside Jean's Home Assistant 2026.12.1 container against the installed files.
- Covered initial credential-fetch failure; repeated socket/TLS failures; ordinary disconnect; three credential renewals with failed reconnects followed by recovery; failed credential fetch preserving an existing connection; unload during an executor connection; stale callbacks; failed publishes and both stages of multi-frame controls.
- Failure injection used mocked network clients and accelerated scheduler ticks. These tests did not interrupt Jean's network or operate lights.
- Fatal-error lint, compilation, and git diff whitespace checks passed. The original repository has unrelated pre-existing style lint findings; those were not rewritten.

## Live installation
- Installed on Jean's HA, preserving entity IDs and account configuration.
- Restarted HA once to load changed Python modules; integration entry loaded.
- Diagnostics: MQTT connected, hub online. Child lights offline because they are unplugged, as confirmed by the user.
- Brand API returned HTTP 200 image/png for icon, high-resolution icon, dark icon, logo and dark logo, with placeholder=no.
- No physical light-control claim; no real network outage or hour-long credential expiration was forced.

## Rollback and source
- Prior live source: /config/.codex_backups/noma-before-0.2.1-20261210.tar.gz
- Development checkout: /srv/codex/noma-review-20261210/repo
- Branch: fix/mqtt-recovery-and-brand, based on d2c9097.
- Source changes have not been pushed or published upstream.
