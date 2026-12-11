# Hub availability evidence

The inspected Advanced Christmas Android app (4.2.2) uses a dedicated cloud online-list endpoint, separate from device discovery:

- `MyApp.M()` requests `/thing/linelist` and its callback reads the response's `devices` list as currently online addresses.
- `MainActivity` handler message 7 invokes that check when cloud checks are needed. The handler reschedules after 30,000 ms normally and 5,000 ms while `sf` is set. The inspected assignments show `sf` used during connection/mode switching and recovery; this is not evidence of a general five-second background polling requirement.
- MQTT callbacks deliver device status frames separately. A successful connection to the MQTT broker is not proof the hub is online.

NOMA Connect therefore uses one shared 30-second online-list coordinator per loaded Christmas account. Full device discovery retains its five-minute interval; the lightweight online check does not request every light's status or issue control commands. Hubs are matched by normalized addresses. An empty successful list means no devices reported online; an invalid/failed response makes the sensor unavailable rather than falsely reporting every hub offline. The poller stops when its parent coordinator is unloaded.

This follows the app's normal cloud presence-check interval. It does not guarantee a physical disconnect will be reported within exactly 30 seconds: backend reporting delay can add latency. No physical unplug/replug timing test was performed.

## Separate local connectivity

Local-first builds also expose a Local Online diagnostic sensor on each hub.
It reports the established Home Assistant-to-hub LAN TCP session. This works during
cached startup without cloud sign-in. It does not measure Wi-Fi association or
prove that the hub's child lights are reachable. A silent session times out after
90 seconds. The existing Online sensor continues to report the cloud online list
under its existing entity ID.

On Jean's installation, the read-only post-restart check showed Local Online on
while the cloud Online sensor was unavailable and cloud authentication was absent.
