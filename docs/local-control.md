# Local control

NOMA Cloud has optional LAN transports for Advanced Christmas and Ayla-backed
NOMA iQ products. Enable each family separately through the integration's
**Configure → Local control** form.

This is experimental support based on app inspection and offline transport tests.
Physical command operation has not been verified for either family. No live
light commands were used during development.

## Setup

1. Enter Home Assistant's private LAN IPv4 address as the callback address.
2. Enable local control for the desired family.
3. For iQ, select a free callback TCP port. The default is 8081. Each iQ account
   needs a distinct port.
4. Save. Home Assistant reloads the integration with the selected transport settings.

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
The existing cloud-reported Hub Online sensor continues to describe the cloud
online list.

For iQ, the authenticated cloud API supplies per-device LAN keys. Home Assistant
stores them in its private integration storage. The callback listener validates
the device's actual TCP peer and delegates the encrypted session to aioayla-lan.
Reported capabilities and read-only property flags continue to govern writes.
The app catalogue's cloud-only properties keep using the cloud path. Operations
containing any such property use the cloud for the whole operation.

Commands prefer a connected compatible LAN session. If a session is unavailable
before a command starts, the existing cloud path is used. An uncertain local write
acknowledgement raises an error and requests readback. It is never automatically
repeated through the cloud. A successful socket send alone does not establish a
physical state change.

## Cloud dependency and outages

Cloud sign-in and discovery are still required during integration startup or
reload. This version supplies cloud-assisted local control. It does not provide
cloud-free onboarding or a cold start during a vendor outage.

After discovery, established local connections can continue through a temporary
cloud request failure. State and availability follow live local connections.
Devices without a working local connection become unavailable when cloud polling
fails. Authentication rejection still follows Home Assistant's reauthentication
flow. Cloud polling continues to reconcile discovery and capability information.

Disabling local control through Configure and saving closes its sessions on
reload. Unload also closes listeners and cancels background tasks.

## Scope and evidence

Advanced Christmas implements the app's standalone Gen 1 and Smart 2.0 hub command
paths. Offline loopback tests cover fragmented reports, coalesced reports, hub child
routing, command fallback, and session cleanup. Firmware differences remain possible.

iQ LAN support depends on the particular device's reported LAN capability and
firmware. The two Edison bulbs reported LAN support in a read-only cloud check.
That observation does not establish physical command support or compatibility
with every Ayla-backed catalogue model.

The excluded Tuya-backed lock and Smoke/CO models remain outside this integration.
Grow-light spectrum selection and the other documented pending features retain
their existing scope.

The iQ transport uses [aioayla-lan](https://github.com/Dr-Blank/aioayla-lan),
version 0.2.5, under Apache-2.0. That library describes itself as pre-alpha and
reports its own hardware testing against FGLair air conditioners.
