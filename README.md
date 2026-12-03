# KanexPro for Home Assistant

Works with Home Assistant.

Control KanexPro matrix switchers, presentation switchers, video walls, KVMs, extenders, amplifiers, audio matrices, keypads, touch panels and AV-over-IP controllers with their encoders and decoders from Home Assistant, over your local network. Each box's controls and readings appear as Home Assistant entities: inputs, outputs, volume, mute, power, presets and status.

- 80 KanexPro models in one integration
- Set up by IP address in the Home Assistant UI; no cloud, no extra software
- Polls each box every 15 seconds by default (changeable in the integration's options)

## Install

**With HACS:** HACS > Integrations > search for **KanexPro** > Download, then restart Home Assistant.
(Before it is listed in HACS, add `https://github.com/kanex1/kanexpro-homeassistant` under HACS > Custom repositories, category Integration.)

**By hand:** copy `custom_components/kanexpro` into your Home Assistant `config/custom_components/` folder and restart Home Assistant.

## Add a box

1. Settings > Devices & services > Add integration > **KanexPro**.
2. Pick the model.
3. Enter the box's IP address (the port is filled in). A box controlled through its controller (AV-over-IP encoders and decoders) asks for the controller's IP address and the box's number in the controller's list.
4. Setting up only reads the box; nothing on it is changed. The device and its entities then appear under the integration.

Give each box a fixed IP address or a DHCP reservation. Home Assistant must reach it on its control port.

Each model's guide, with every entity and what it does, is on [kanexpro.com/control-systems/homeassistant](https://www.kanexpro.com/control-systems/homeassistant).

## Licence

Apache License 2.0 for the code in this repository; see [LICENSE](LICENSE) and [NOTICE](NOTICE). The KanexPro name and logo are trademarks of KanexPro and are not covered by the licence.
