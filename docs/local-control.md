# Local control

NOMA Connect tries LAN control first by default for Advanced Christmas and
Ayla-backed NOMA iQ products. It automatically detects Home Assistant's LAN
callback address and uses cloud fallback when a local session is unavailable.

This is experimental support based on app inspection and offline transport tests.
A live test through Jean's Home Assistant verified LAN on/off and brightness
commands and device readbacks for one a19-edison bulb (Ramsey 2), then restored its
starting power, brightness, and color-temperature values. The remaining catalogue
and Advanced Christmas command paths retain offline validation. Visual confirmation
of the emitted light and a vendor Internet outage test were not performed.

## Setup

The default setup automatically enables local transport for each configured family.
**Configure → Local control** provides advanced network overrides and per-family
disable switches for troubleshooting. Leave the callback address blank for automatic
selection through Home Assistant's network settings. Leave the iQ callback port at
0 to allocate an available port automatically. Container installations with explicit
port publishing can override this with a fixed published port.

Listener startup failures retain cloud fallback and retry on the next account
refresh. Saving network overrides reloads the integration.

Advanced Christmas uses TCP 8080, which its app protocol fixes. All Christmas
accounts share this listener and must use the same callback address. The integration
broadcasts that address over UDP to port 5987 every three seconds. Devices must
be on the same broadcast network. The host must have TCP 8080 available.

iQ devices must be able to connect back to the selected TCP port. Container
installations need these ports reachable at the configured IPv4 address.
Ayla reports whether a device permits LAN mode and supplies its local address.
Unsupported devices continue using the cloud. Another active LAN client, including
the official app, can compete for an Ayla device's single LAN session.

## Operation

The existing entities and IDs use the selected transport.

For Advanced Christmas, established LAN connections receive the existing binary
commands, with the same hub child-address wrapper used by MQTT. Incoming LAN
reports update entity state. Connected devices receive read-only status requests
every 30 seconds, and hubs receive read-only child online-list requests.
Each hub has two diagnostic connectivity sensors. The existing Online sensor
retains its entity ID and describes the cloud online list. Local Online independently
reports the established LAN TCP session, including during cloud-free cached startup.
Local Online is off when the listener is running without a hub session, and
unavailable when local monitoring is disabled, the listener is stopped, or the hub
has been removed. A silent session times out after 90 seconds. These signals
describe their respective connections and do not establish child-light availability.

For iQ, the authenticated cloud API supplies per-device LAN keys. Home Assistant
stores them in its private integration storage. The callback listener validates
the device's actual TCP peer and delegates the encrypted session to aioayla-lan.
Reported capabilities and read-only property flags continue to govern writes.
The app catalogue's cloud-only properties keep using the cloud path. Operations
containing any such property use the cloud for the whole operation.

Commands prefer a connected compatible LAN session. If a session is unavailable
before a command starts, the existing cloud path is used. For properties without write acknowledgements, a fresh matching LAN readback
confirms the command. An unacknowledged write also requests fresh LAN readback.
If that cannot confirm the value, the operation raises an error. It is never
automatically repeated through the cloud. A successful socket send alone does not establish a
physical state change.

## Cloud dependency and outages

After an initial successful cloud discovery, Home Assistant privately caches
account-bound device identities and capability metadata. iQ also retains its
existing per-device LAN keys. Subsequent startup and reload use this cache before
cloud authentication, reconnect LAN sessions, and mark restored devices unavailable
until live LAN connectivity returns.

A live restart test on Jean's installation confirmed cached startup for both families,
with cloud_authenticated false, one Christmas LAN connection, and two iQ LAN
connections. These checks used read-only connection and state observations.

When all known devices/endpoints have live LAN sessions, normal polling uses LAN.
Cloud discovery metadata is refreshed every six hours. A cloud outage does not
prevent cached local startup or established local operation. Missing local sessions
can still use cloud fallback, which signs in when needed.

Initial discovery, devices added to the account, changed account identity, missing
cache data, changed LAN addresses, and replacement/revoked iQ LAN keys can require cloud access. Discovery
of newly added devices may wait for the next metadata refresh. Cache data belongs
to the selected account and is rejected after an account identity change.

During cached Christmas startup Local Online reports the LAN session. The existing
cloud-reported Online sensor remains unavailable until a cloud session is established.
It does not initiate cloud sign-in solely to populate that diagnostic sensor.

After discovery, established local connections can continue through a temporary
cloud request failure. State and availability follow live local connections.
Devices without a working local connection become unavailable when cloud polling
fails. Authentication rejection requests Home Assistant reauthentication while established
local connections continue. Rejected credentials use a 15-minute metadata retry
interval. Cloud metadata refresh reconciles discovery and capability information.

Disabling local control through Configure and saving closes its sessions on
reload. Unload also closes listeners and cancels background tasks.

## Scope and evidence

Advanced Christmas implements the app's standalone Gen 1 and Smart 2.0 hub command
paths. Offline loopback tests cover fragmented reports, coalesced reports, hub child
routing, command fallback, and session cleanup. Firmware differences remain possible.

iQ LAN support depends on the particular device's reported LAN capability and
firmware. The two Edison bulbs reported LAN support in a read-only cloud check.
The subsequent Ramsey 2 live LAN command/readback test covers one Edison bulb.
Compatibility with every Ayla-backed catalogue model remains unverified.

The excluded Tuya-backed lock and Smoke/CO models remain outside this integration.
Grow-light spectrum selection and the other documented pending features retain
their existing scope.

The iQ transport uses [aioayla-lan](https://github.com/Dr-Blank/aioayla-lan),
version 0.2.5, under Apache-2.0. That library describes itself as pre-alpha and
reports its own hardware testing against FGLair air conditioners.

## Wi-Fi signal measurements

iQ devices reporting wifi_rssi expose a diagnostic Wi-Fi signal strength sensor in
dBm. It uses the device's reported value and follows the same local-first property
updates as its other entities. Both Edison bulbs reported this property in live
read-only checks.

The Christmas hub's inspected cloud metadata and app protocol do not establish a
Wi-Fi association flag or an RSSI query. Its Local Online sensor continues to
describe the Home Assistant-to-hub TCP connection. Wi-Fi association and RSSI
sensors for that hub require additional protocol evidence.
