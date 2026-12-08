"""Constants for the KanexPro integration."""
import re

DOMAIN = "kanexpro"
CONF_MODEL = "model"
CONF_BOX = "box_number"
CONF_ROLE = "role"
CONF_POLL = "poll_seconds"
CONF_CONNECT = "connect_to"
DEFAULT_POLL = 15


def entry_role(data, unique_id) -> str:
    """An encoder's or decoder's entry: "enc" or "dec". The role it was added as; one set up by hand (the box step of a
    model with no set_as) has none stored, so its model's -ENC / -DEC, else its id (any case), else a decoder."""
    if data.get(CONF_ROLE):
        return data[CONF_ROLE]
    model = str(data.get(CONF_MODEL) or "").upper()
    if model.endswith("-ENC"):
        return "enc"
    if model.endswith("-DEC"):
        return "dec"
    return "enc" if re.search(r"-enc(\d|-|$)", unique_id or "", re.I) else "dec"
EVENT = "kanexpro_event"
PLATFORM_OF = {
    "trigger": "button",
    "toggle": "switch",
    "combo": "select",
    "knob": "number",
    "words": "text",
    "led": "binary_sensor",
    "text": "sensor",
}
PLATFORMS = sorted(set(PLATFORM_OF.values()) | {"media_player", "camera"})

EVERYDAY_OPS = frozenset((
    "route", "input", "source", "show", "rx_input", "audio_source", "sound_from", "wall_group",
    "volume", "out_volume", "mute", "out_mute", "audio_mute", "room_mute", "mics", "mics_mute", "bt_volume", "bt_mute",
    "in_dca_vol", "in_dca_mute", "out_dca_vol", "out_dca_mute",
    "power", "display_power", "layout", "multiview",
))
RARE_OPS = frozenset((
    "preset_save", "preset_clear", "eq_clear", "in_eq_clear", "out_eq_clear", "eq_reset", "in_exp_clear", "out_lim_clear",
    "duck_off", "bt_paired_clear", "dante_events_clear", "dante_search", "dante_routes", "dante_presets", "gpio_status",
    "rx_reset", "clock", "time_zone", "id_led", "find", "beep", "lcd", "show_id", "edid", "hdcp", "in_hdcp", "input_hdcp",
    "out_hdcp", "output_hdcp", "rx_hdcp", "display_off_time", "display_on_time", "display_off_timer", "display_on_timer",
    "auto_power_timer", "osd_off", "osd_info", "button_red", "button_blue", "red", "blue", "backlight", "fan",
    "in_sensitivity", "in_stereo", "out_stereo", "eq_stereo", "in_eq_stereo", "delay", "in_delay", "auto_standby",
    "front_lock", "front_keys", "menu_lock", "ir", "standby_mode", "macro_stop", "trigger_off",
    "route_signal", "route_av", "route_rs232", "route_usb",
))


def made(ctl) -> bool:
    """Is this control made into an entity at all? Not a step control whose setting has its own control."""
    return not (ctl.get("op") or "").endswith("_step")


def look(ctl, zone_parts=frozenset()):
    """(entity category: None | "config" | "diagnostic", enabled by default) for one control. A zone's own parts are
    "config": the zone's card already shows its source, volume, mute and power."""
    op = ctl.get("op")
    if not op:
        return "diagnostic", True
    if op in RARE_OPS:
        return "config", False
    if op == "route" and (ctl.get("fixed") or {}).get("out") == 0 and not ctl.get("key"):
        return "config", True
    if ctl["name"] in zone_parts or op not in EVERYDAY_OPS:
        return "config", True
    return None, True


def zone_parts(profile, itself=False, names=None):
    """The controls a zone is made of (media_player.zones_for): source, volume, mute, power -- each a
    control's name or an on / off pair. names = the controls this box has (its role): a zone with neither its source nor
    its volume among them is not made, so its parts stay where they are."""
    out = set()
    for z in ([] if itself else profile.get("zones", [])):
        if names is not None and z.get("source") not in names and z.get("volume") not in names:
            continue
        for k in ("source", "power", "volume", "mute"):
            ref = z.get(k)
            if isinstance(ref, dict):
                out.update(v for kk, v in ref.items() if kk in ("on", "off") and v)
            elif ref:
                out.add(ref)
    return frozenset(out)
