# KanexPro for Home Assistant

Works with Home Assistant.

Control KanexPro matrix switchers, presentation switchers, video walls, KVMs, extenders, amplifiers, audio matrices, keypads, touch panels and AV-over-IP controllers with their encoders and decoders from Home Assistant, over your local network. Each box's controls and readings appear as Home Assistant entities: inputs, outputs, volume, mute, power, presets and status.

- 93 KanexPro models in one integration
- Set up by IP address in the Home Assistant UI; no cloud, no extra software
- Polls each box every 15 seconds by default (changeable in the integration's options)

## Install

[![Add to Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=kanex1&repository=kanexpro-homeassistant&category=integration)

**From the Marketplace (Home Assistant 2026.11 or newer):** Settings > **Marketplace**. KanexPro is not in its list yet, so a search does not find it. A warning comes first: tick **I understand the risks and agree**, Continue. Then **Add from link**. GitHub link: `https://github.com/kanex1/kanexpro-homeassistant`, Type: **Integration**, Add. Open KanexPro, **Install**, then **Restart Home Assistant**.
The first time, Home Assistant asks you to connect a GitHub account (once per home).

### More options

- **By hand:** on this page, **Code** > **Download ZIP**, and unpack it. In Home Assistant's App store install **Samba share** (or **Terminal & SSH**) to reach its files. In the `config` folder make a folder `custom_components` if there is none, copy the `kanexpro` folder from the ZIP's `custom_components` into it, and restart Home Assistant.
- On Home Assistant 2026.10 or older? Use HACS: add `https://github.com/kanex1/kanexpro-homeassistant` as a custom repository (type Integration).

## Add a box

1. Settings > Devices & services > Add integration > **KanexPro**. If other products were found, you see "Want to add these discovered devices?": choose **Set up another instance of KanexPro**.
2. Choose **Type an IP address**, then pick the model. (Or **Search the network**: each box it finds shows under Discovered.)
3. Enter the box's IP address (the port is filled in). A box controlled through its controller (AV-over-IP encoders and decoders) asks for the controller's IP address and the box's number in the controller's list.
4. Setting up only reads the box; nothing on it is changed. The device and its entities then appear under the integration.

Give each box a fixed IP address or a DHCP reservation. Home Assistant must reach it on its control port.

Each model's guide, with every entity and what it does, is on [kanexpro.com/control-systems/homeassistant](https://www.kanexpro.com/control-systems/homeassistant).

## Licence

Apache License 2.0 for the code in this repository; see [LICENSE](LICENSE) and [NOTICE](NOTICE). The KanexPro name and logo are trademarks of KanexPro and are not covered by the licence.
