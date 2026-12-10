# Account authentication

Advanced Christmas and NOMA iQ do not obtain their sessions through the same login API.

- Advanced Christmas Android app (`com.echo.noma_christmas`, inspected version 4.2.2): Gemmy/Echo OAuth password-grant login at `noma-api.echo-xm.com/oauth/access_token`; cloud device discovery under that same host.
- NOMA iQ Android app (`com.canadiantire.noma`, inspected version 6.9.1 / 167): Ayla `UsernameAuthProvider` uses `users/sign_in.json`, with the field user service at `user-field.aylanetworks.com`. Ayla device services use `ads-field.aylanetworks.com`.

These facts were checked in the inspected app code, not inferred merely from the integration's two client implementations. Separate service endpoints and session handling do not establish that a particular person has accounts on both services, or that their passwords match.

Automatic setup submits the single user-entered credential pair to both services, concurrently, and creates one Home Assistant entry when at least one account authenticates. Each successful service retains its own coordinator/session. A service rejecting the credentials is not repeatedly retried; a temporary startup outage retries with backoff from 60 seconds to 15 minutes without unloading the working service. Previously connected services requesting reauthentication cannot be silently discarded when validating a replacement password.

No account is created, no devices are re-paired and no device-control settings are written by automatic discovery. Existing single-service entries retain their original behavior until explicitly reconfigured. Different credentials can still be entered separately using the advanced service selection. No live iQ account was available for validation.
