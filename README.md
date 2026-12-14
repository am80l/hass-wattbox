[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)

[![hacs][hacsbadge]][hacs]
![Project Maintenance][maintenance-shield]
[![BuyMeCoffee][buymecoffeebadge]][buymecoffee]

[![Discord][discord-shield]][discord]
[![Community Forum][forum-shield]][forum]

# hass-wattbox

[Home Assistant](home-assistant) Custom Component to integrate with [WattBox][wattbox].

Easiest way to install this component is through [HACS][hacs].

## Command Confirmation

An outlet can take a moment to report its new state after accepting a command.
The integration sends the command once, waits one second, then checks status
every two seconds for up to 15 seconds. Individual and master switches only
report success after a fresh status response confirms the requested state.
Temporary read failures are retried within that window; commands are not resent.
If confirmation times out, check the outlet before issuing another command.

## Total Energy compatibility

Both YAML and UI setup use Home Assistant's integral sensor. WattBox passes
`hass` on older releases and leaves device class inference to Core on releases
that accept `device_class`. Total Energy finds the power sensor by its registered
ID at setup, including after a rename. On first setup it follows Core's naming
rules for devices such as `WattBox-HTTP`. It keeps its existing unique ID,
trapezoidal method, two decimal places and five-minute maximum interval.
If a Core constructor change raises a type error, WattBox logs the failure and
still registers direct measurements.

Run `python -m unittest discover -s tests -v` with pywattbox 0.9.0 and getmac.
CI covers Core 2025.10.0 (Python 3.13 with `pycares<5`) and Core 2026.10.2,
2026.11.2 and 2026.12.2 (Python 3.14).

## Configuration

### Startup Recovery

Each YAML-configured WattBox connects independently in the background. A device
that is slow or offline retries every 30 seconds without preventing other
WattBoxes from loading. UI-configured devices use Home Assistant's setup retries.
The initial HTTP status read uses the same tolerant transport as later updates,
including handling devices that omit the end of a chunked response. Startup and
retries only read status; they never change outlet power.

### UI Configuration (Recommended)

Starting with version 1.0.0, this integration supports UI-based configuration through the Home Assistant interface:

1. Go to Configuration → Integrations
2. Click "Add Integration"
3. Search for "WattBox"
4. Enter your WattBox connection details:
   - **Host**: IP address of your WattBox device
   - **Port**: Port number (default 80 for HTTP, 22/23 for SSH)
   - **Username**: Authentication username (default: wattbox)
   - **Password**: Authentication password (default: wattbox)
   - **Name**: Friendly name for your WattBox device

Each WattBox will now appear as a **device** in Home Assistant with all its entities (sensors, switches, etc.) grouped under it.

### YAML Configuration (Legacy)

Configuration through `configuration.yaml` is still supported for backward compatibility.

Example Config:

```yaml
wattbox:
- name: WattBox-HTTP
  host: !secret wattbox1_ip
  port: 80
  username: !secret wattbox1_username
  password: !secret wattbox1_password
  name_regexp: "^Fixed Prefix (.*)$"
  skip_regexp: "SKIP"
  scan_interval: 00:00:10
- name: WattBox-SSH
  host: !secret wattbox2_ip
  port: 22
  username: !secret wattbox2_username
  password: !secret wattbox2_password
  scan_interval: 00:00:20
  resources:
  - auto_reboot
  - mute
  - safe_voltage_status
  - current_value
  - power_value
  - voltage_value
```

Configuration Options:

- **`host`**: Host IP of the WattBox (Required)
- **`name`**: Name for the WattBox (Default WattBox)
- **`port`**: Port of the HTTP interface (Default 80)
- **`username`**: Username for authentication (Default wattbox)
- **`password`**: Password for authentication (Default wattbox)
- **`scan_interval`**: A time interval run updates at (Default 30s, format HH:MM:SS)
- **`resources`**: A list of resources to enable (Default all of them)
- **`name_regexp`**: A regexp to extract the name to use for the outlet instead of just the index. If there is a match group, it is used, else the whole match is used.
- **`skip_regexp`**: A regexp to use that, if the outlet name matches, the outlet is not added as a switch entity.

Resources:

- audible_alarm
- auto_reboot
- battery_health
- battery_test
- cloud_status
- has_ups
- mute
- power_lost
- safe_voltage_status
- battery_charge
- battery_load
- current_value
- est_run_time
- power_value
- voltage_value

Be careful, if the WattBox controls the power to its own networking equipment you can turn it off and not have remote access until you fix it. You may even have to plug it in elsewhere to get back online and turn that outlet back on in HA. You can use the `skip_regexp` option for those outlets.

Master switch will turn on / off all the switches that the physical switch on the box does. You can config that through the UI on the wattbox directly. If ALL of the switches controlled by Master are on, then Master will be on. Otherwise it will be off. If any outlets on a wattbox are skipped via `skip_regexp` then
the master switch for that wattbox will also not be added as an entity.

Based on: [ludeeus/integration_blueprint][blueprint]

<!---->

---

[wattbox]: https://www.snapav.com/shop/en/snapav/wattbox
[hacs]: https://hacs.xyz/
[blueprint]: https://github.com/ludeeus/integration_blueprint
[buymecoffee]: https://www.buymeacoffee.com/eseglem
[buymecoffeebadge]: https://img.shields.io/badge/buy%20me%20a%20coffee-donate-yellow
[commits-shield]: https://img.shields.io/github/last-commit/eseglem/hass-wattbox
[commits]: https://github.com/eseglem/hass-wattbox/commits/master
[discord]: https://discord.gg/Qa5fW2R
[discord-shield]: https://img.shields.io/discord/330944238910963714
[forum-shield]: https://img.shields.io/badge/community-forum-brightgreen
[forum]: https://community.home-assistant.io/
[license-shield]: https://img.shields.io/github/license/eseglem/hass-wattbox
[maintenance-shield]: https://img.shields.io/badge/maintainer-Erik%20Seglem%20%40Bedon292-blue
[hacs]: https://github.com/custom-components/hacs
[hacsbadge]: https://img.shields.io/badge/HACS-Custom-orange
[home-assistant]: https://github.com/home-assistant/core
