# Home Assistant Custom Integration - ViewSonic Controller

## Overview

A Home Assistant custom integration for controlling networked ViewSonic devices over the LAN:

- **Projectors** using the RS-232/LAN Control Protocol Specification V1.5 (TCP port 4661): power, source, volume and mute.
- **Commercial displays** (CDE/LFD series) using the LFD RS-232 & LAN Protocol (TCP port 5000): power, source, volume and mute plus picture, audio, lock and remote control settings.

This Project is heavily based on [nfeuerhelm/ha-proj-viewsonic](https://github.com/nfeuerhelm/ha-proj-viewsonic) that adds commercial display support.

## Supported devices

- ViewSonic projectors
  - One of: ls510w, ls510wh, ls560w, ls560wh, ls610hdh, ls610wh, ls832wu, pa504w, pa700s, pa700w, pa700x, ps502w, ps502x, px701-4ke, px704hd, px728-4k, px748-4k, px749-4k
  - Use 'unknown' for other ViewSonic projectors supporting the RS-232/LAN Control Protocol Specification V1.5
  - Projectors supporting older versions of the protocol may work using 'unknown', but your mileage may vary
  - **Pro9 series projectors are not supported**
- ViewSonic commercial displays
  - One of: cde75g3-1c
  - Use 'display-unknown' for other ViewSonic commercial displays supporting the LFD RS-232 & LAN Protocol

Home Assistant needs a working network connection to the device.

### Projectors

For full functionality, enable `Standby LAN Control` found in `ADVANCED` → `LAN Control Settings` or a similar menu location. Without it the projector can't be turned on from Home Assistant, as it closes its control port in standby.

Entities:

- `media_player`: power, volume set/step (the projector uses a 0-20 scale), mute and source
- `binary_sensor`: connection (whether the projector's control port is reachable)

### Commercial displays

- Commercial displays close their LAN control port in standby. They are turned on via Wake-on-LAN, so Home Assistant must be on the same network segment as the display. The display's MAC address is read automatically the first time the integration connects while the display is on.
- Turning on takes around 10-20 seconds before the display can be controlled again.
- Volume is reported in the range 0-100 and volume up/down steps are supported.
- The labels configured for each input on the display are available in the `input_labels` attribute of the media player, and whether the current input has a signal in `signal_detected`.
- The display handles only one control connection reliably, so avoid running other LAN control software against it at the same time.

Entities are grouped by the cards on the device page. While the display is off they keep showing their last known values; changing a setting while it is off fails with an error asking to turn it on first.

| Card          | Entities                                                                                                                                                                                                        |
| ------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Controls      | Media player (power, volume set/step, mute, source), Remote, Backlight, Freeze picture, Remote up/down/left/right/OK/input/menu/exit buttons                                                                    |
| Sensors       | Signal detected                                                                                                                                                                                                 |
| Configuration | **Audio** bass\*, treble\*, balance\* · **Lock** buttons, menu, power · **Picture** backlight, brightness, color, color mode\*, contrast, size\*, tint · **System** clock sync, menu language\*, remote control |
| Diagnostic    | Connection, Temperature, Operating hours                                                                                                                                                                        |

\* The display accepts these settings but cannot report them back. Home Assistant shows the last value it set (restored across restarts), so changes made with the remote or on-screen menu are not reflected.

Not supported by the display over LAN: sharpness (read-only, not exposed), surround sound, PIP, video wall/tiling.

#### Remote

The `remote` entity sends keys like the display's own remote control, which makes it usable with remote cards and dashboards:

```yaml
action: remote.send_command
target:
  entity_id: remote.living_room_tv_remote
data:
  command: [menu, down, enter]
  num_repeats: 1
  delay_secs: 0.4
```

| Command                                     | Action                                       |
| ------------------------------------------- | -------------------------------------------- |
| `up`, `down`, `left`, `right`               | Navigation keys                              |
| `enter` (`ok`, `select`)                    | Enter / OK                                   |
| `menu`, `exit` (`back`), `input` (`source`) | Menu, exit and input keys                    |
| `0` - `9`                                   | Number keys                                  |
| `volume_up`, `volume_down`, `mute`          | Volume step and mute toggle                  |
| `power`                                     | Power toggle (`remote.turn_on/off` work too) |

Commands are case-insensitive and Android TV style names such as `DPAD_UP` or `DPAD_CENTER` are accepted as well. Like everything else, keys only work while the display is on.

## Installation

1. Download this repository.
2. Copy the `custom_components/viewsonic_controller` directory into `/config/custom_components/` on your Home Assistant instance.
3. Restart Home Assistant.

## Configuration

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=viewsonic_controller)

1. Go to `Settings` → `Devices & Services` → `Add Integration`.
2. Search for "ViewSonic Controller" and select it.
3. Enter the host, a name, the model and whether to reduce network traffic (poll every 30 instead of every 5 seconds).

Host, model and the traffic setting can be changed later via `Configure` on the integration entry. Changes are applied right away; when the host changes, existing entities and their history are kept.

## Contributing

Issues and pull requests are welcome via [Gitlab](https://git.voidlesity.dev/ha/viewsonic/issues).

### Project structure

| File                                       | Purpose                                                                             |
| ------------------------------------------ | ----------------------------------------------------------------------------------- |
| `projector.py`, `lfd.py`                   | Async protocol clients for projectors and displays (no Home Assistant dependencies) |
| `coordinator.py`                           | One coordinator per device: owns the connection, polls, and sends commands          |
| `entity.py`                                | Base entities; unique IDs are `viewsonic_<host>_<key>`                              |
| `media_player.py`, `binary_sensor.py`      | Entities shared by projectors and displays                                          |
| `number.py`, `select.py`, `switch.py`, ... | Display-only entities, each defined by a list of entity descriptions                |
| `const.py`                                 | Models, config keys and polling intervals                                           |

To add a display setting, add an entity description to the matching platform; settings that can be read back also need an entry in `DISPLAY_POLLED_SETTINGS` in `coordinator.py`.

## License

This project is licensed under the [MIT License](LICENSE).

## Credits

Originally developed by [@nfeuerhelm](https://github.com/nfeuerhelm) based on the [ViewSonic projector protocol](./docs/RS-232%20LAN%20Control%20Protocol%20Specification%20V1.5.pdf). Commercial display support is based on the [ViewSonic LFD RS-232 & LAN Protocol v3.3.1](./docs/LFD%20RS-232%20LAN%20Protocol%20V3.3.1.pdf).

## Trademark Legal Notices

All product names, trademarks and registered trademarks in this repository, are property of their respective owners. All product information in this repository is used by the project for identification purposes only.

The use of these names, trademarks and brands appearing in this repository, do not imply endorsement.
