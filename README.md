# ABUS wAppLoxx Control for Home Assistant

Unlock your ABUS wAppLoxx doors from Home Assistant, see whether the alarm system is
armed and, if you want, arm and disarm it. The integration talks to the device in your own network, without a cloud.

> Unofficial project, not made or supported by ABUS.

## What you get

| Entity | Purpose |
|---|---|
| One **lock** per door | Unlock the door, or end the release early |
| One **alarm system** sensor | `armed`, `disarmed` or `changing` |
| One **alarm control panel**, optional | Arm and disarm the alarm system |

The state updates every two seconds. Every part works without the others: you can use
only the doors, or only the alarm system.

### What "locked" means

A wAppLoxx cylinder does not turn the bolt by itself. "Unlock" releases the cylinder
for the time set on the device, so that you can turn it by hand. After that it is
"locked" again.

**"Locked" does not mean that the door is closed or bolted.** The device does not know
that.

## Requirements

- ABUS wAppLoxx **Control**. The Pro models are not tested.
- Home Assistant 2026.11 or newer.

## Set up

### 1. Create a user on the device

Log in to the web page of the device as administrator and create a user only for Home
Assistant:

- **Web access:** on, with a long password.
- **Access groups:** a group with the doors Home Assistant may unlock. Without a group,
  no locks appear.
- **Arm/disarm:** only if you want to do that from Home Assistant.
- **Log access:** leave off. It is not needed.

Then log out. The device refuses all other users while an administrator is logged in.

### 2. Install the integration

[![Open this repository in the Marketplace of your Home Assistant.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=ptts&repository=ha-abus-wapploxx&category=integration)

Or open **Settings > Marketplace** and add `https://github.com/ptts/ha-abus-wapploxx`
as a custom repository of the type "Integration". New versions then appear as normal
updates.

Without the Marketplace: copy `custom_components/abus_wapploxx` into the `custom_components` folder of your
Home Assistant configuration and restart.

### 3. Add the device

[![Start the setup in your Home Assistant.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=abus_wapploxx)

Or open **Settings > Devices & services > Add integration**, search for
**ABUS wAppLoxx Control** and enter the address, username and password. Give the device
a fixed IP address in your router.

### 4. Optional: arm and disarm

This is off at first. Open the options of the integration under **Settings > Devices &
services** and turn on **Arm and disarm the alarm system**. Home Assistant checks that
the device user has the permission and tells you if not.

## Security

- The connection is always encrypted. The certificate of the device is generic and
  self-signed, so Home Assistant cannot verify that it talks to the real device. Use
  it only in a network you trust.
- A door that belongs to the alarm system cannot be unlocked while that system is
  armed. The integration checks this right before every command.
- A command is never repeated when its result is unclear.
- Arming and disarming is off by default. The integration reads the state before it
  sends the command, and never uses the "forced disarm" of the device.
- A wrong password is tried once. Then Home Assistant asks you for a new one.
- Everyone who can use the lock or the alarm control panel in Home Assistant can unlock
  the door or disarm the alarm system. Think twice before you expose them to voice
  assistants or automations.
- Diagnostics contain no names, addresses or credentials.

## Troubleshooting

| Problem | Reason and solution |
|---|---|
| No locks | The device user has no access group, or the group has no doors. Home Assistant also shows this under **Repairs**. |
| Everything is unavailable | An administrator may be logged in to the device. It recovers within seconds after they log out. |
| "The user is already logged in" | The device allows one session per user. Use a separate user for Home Assistant. After a crash, the old session ends within ten minutes. |
| Login is blocked | Too many wrong passwords. The device names a waiting time, and the integration respects it. |

## Development

```shell
uv sync
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest
```

The tests run against a fake device, never against a real one.
[docs/protocol.md](docs/protocol.md) describes the interface of the device.

## License

[MIT](LICENSE)
