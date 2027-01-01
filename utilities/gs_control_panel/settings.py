"""The settings that the control panel shows.

Each setting is one key of the Appletini configuration file. The firmware
writes these keys in `config_menu_build_settings()` and reads them in
`config_menu_parse_key_value()` (appletini-one, ps_sources/frontend/
config_menu.c). The control panel reads the text `key=value` for each key and
sends the same text to change a value. A key that the firmware does not send
shows as a dimmed control.

    check(key, label)                    ON / OFF check box
    choice(key, label, [(text, value)])  pop-up menu; `value` is the file text
    number(key, label, values, text)     pop-up menu of numbers

A page holds at most seven settings, one below the other. The panel is
296 pixels wide, so it also fits a 320-mode desktop.
"""

OFF_TO_STRONG = [("Off", "OFF"), ("Light", "LIGHT"), ("Medium", "MEDIUM"),
                 ("Strong", "STRONG")]
BORDER_COLORS = ["Black", "Deep red", "Dark blue", "Purple", "Dark green",
                 "Dark gray", "Medium blue", "Light blue", "Brown", "Orange",
                 "Light gray", "Pink", "Green", "Yellow", "Aqua", "White"]
GS_SPEEDS = ["TURBO", "1 MHz", "2.8 MHz", "7 MHz", "14 MHz", "28 MHz",
             "33 MHz", "44.4 MHz", "66.67 MHz", "2.6 MHz (Stock)"]
# STATUS byte 98 and the saved preset use the same IDs. Menu order differs.
GS_SPEED_ORDER = [1, 9, 2, 3, 4, 5, 6, 7, 8, 0]
LEGACY_SPEED_ORDER = [i for i in GS_SPEED_ORDER if i < 8]


def check(key, label):
    return {"kind": "check", "key": key, "label": label,
            "values": ["OFF", "ON"]}


def choice(key, label, options):
    return {"kind": "choice", "key": key, "label": label,
            "texts": [text for text, _ in options],
            "values": [value for _, value in options]}


def number(key, label, values, text=str):
    values = list(values)
    return {"kind": "choice", "key": key, "label": label, "numeric": True,
            "texts": [text(v) for v in values],
            "values": [str(v) for v in values]}


def signed(value):
    return f"+{value}" if value > 0 else str(value)


def pan(value):
    return {0: "Left", 15: "Right"}.get(value, str(value))


PLAYER_DEVICES = ([("Automatic", "AUTO")]
                  + [(f"USB device {n}", str(n)) for n in range(1, 9)]
                  + [("Off", "OFF")])


PAGES = [
    ("Display", [
        choice("video.resolution", "Resolution", [
            (name.replace("x", " x "), name) for name in (
                "1024x768", "1200x800", "1280x1024", "1360x768", "1680x1050",
                "1920x1080")]),
        choice("video.size_multiplier", "Picture size",
               [("1x", "1"), ("2x", "2"), ("Largest", "max")]),
        choice("video.scanlines", "Scan lines", OFF_TO_STRONG),
        choice("video.pixel_mask", "Pixel mask", [
            ("Off", "OFF"), ("Aperture", "APERTURE"), ("Shadow", "SHADOW"),
            ("LCD", "LCD"), ("Dot", "DOT")]),
        choice("video.blur", "Blur", OFF_TO_STRONG),
        choice("video.glow", "Glow", OFF_TO_STRONG),
        choice("video.ghosting", "Ghosting", OFF_TO_STRONG),
    ]),
    ("Border", [
        check("video.border.enabled", "Show the border"),
        choice("video.border.color", "Default color",
               [(name, str(i)) for i, name in enumerate(BORDER_COLORS)]),
        choice("video.border.outside", "Around border",
               [("Border color", "FLOOD"), ("Bezel", "BEZEL")]),
        check("video.bezel.visible", "Show the bezel"),
        check("video.format.badge", "Show the format badge"),
        check("video.debug.overlay", "Show the debug overlay"),
    ]),
    ("Levels", [
        number("video.brightness", "Brightness", range(-100, 101, 5), signed),
        number("video.black_level", "Black level", range(-25, 26), signed),
        number("video.contrast", "Contrast", range(0, 201, 5),
               lambda v: f"{v}%"),
        number("video.gamma", "Gamma", range(50, 251, 5),
               lambda v: f"{v // 100}.{v % 100:02d}"),
        check("video.iigs.640_blend", "IIgs 640 RGB blending"),
    ]),
    ("Speed", [
        check("vtw.enabled", "Acceleration"),
        choice("vtw.iigs.speed", "Saved speed",
               [(GS_SPEEDS[i], str(i)) for i in GS_SPEED_ORDER]),
        choice("vtw.iigs.local_ram", "Fast RAM",
               [("Appletini 8 MB", "8"), ("Appletini 14 MB", "14"),
                ("Motherboard", "motherboard")]),
        check("vtw.iigs.video_mirror", "Mirror video on next boot"),
    ]),
    ("Slots", [
        check("ethernet.slot1.enabled", "Slot 1: Uthernet II"),
        check("printing.ssc.enabled", "Slot 1: printer"),
        choice("slot2.card", "Slot 2", [
            ("Empty", "OFF"), ("Mouse", "MOUSE"), ("4Play", "FOUR_PLAY"),
            ("SNES MAX", "SNES_MAX"), ("Phasor", "PHASOR")]),
        check("phasor.slot4.enabled", "Slot 4: Phasor"),
        check("applicard.slot5.enabled", "Slot 5: second processor"),
        choice("slot5.processor", "Processor", [
            ("Z80 Appli-Card", "Z80"), ("AD8088", "AD8088"),
            ("PC Transporter", "TRANSPORTER")]),
        check("disk2.slot6.enabled", "Slot 6: Disk II"),
    ]),
    ("Devices", [
        number("mouse.sensitivity", "USB mouse speed",
               [3, 5, 8, 12, 18, 25, 35, 50, 65, 80, 90, 100, 112, 125, 137, 150], lambda v: f"{v}%"),
        check("clock.enabled", "No-slot clock"),
        check("smartport.ram32.enabled", "32 MB RAM disk"),
        check("usb.sdd.stream.enabled", "USB video stream"),
        check("disk2.activity.visible", "Show Disk II activity"),
        number("disk2.sound.volume", "Disk II sound", range(11),
               lambda v: "Off" if v == 0 else str(v)),
    ]),
    ("Sound", [
        number("phasor.volume", "Volume", range(-8, 9), signed),
        number("phasor.eq.bass", "Bass", range(-8, 9), signed),
        number("phasor.eq.mid", "Middle", range(-8, 9), signed),
        number("phasor.eq.treble", "Treble", range(-8, 9), signed),
        choice("phasor.psg.mode", "Sound chip",
               [("AY-3-8913", "AY8913"), ("YM-2149", "YM2149")]),
        check("phasor.mockingboard.only", "Mockingboard only"),
    ]),
    ("Speech", [
        number("phasor.ssi.volume_db", "Volume", range(-5, 6),
               lambda v: f"{signed(v)} dB"),
        number("phasor.ssi.pan.0", "Chip 1 pan", range(16), pan),
        number("phasor.ssi.pan.1", "Chip 2 pan", range(16), pan),
    ]),
    ("Pan 1", [
        number(f"phasor.pan.{chip * 3 + voice + 1}",
               f"Chip {chip + 1} voice {'ABC'[voice]}", range(16), pan)
        for chip in range(2) for voice in range(3)
    ]),
    ("Pan 2", [
        number(f"phasor.pan.{chip * 3 + voice + 1}",
               f"Chip {chip + 1} voice {'ABC'[voice]}", range(16), pan)
        for chip in range(2, 4) for voice in range(3)
    ]),
    ("Gamepads", [
        choice(f"slot2.player{n}.device", f"Player {n}", PLAYER_DEVICES)
        for n in range(1, 5)
    ]),
    ("Startup", [
        choice("boot.menu.seconds", "Boot menu", [
            ("3 seconds", "3"), ("5 seconds", "5"), ("Open menu", "MENU"),
            ("Wait for key", "UNLIMITED")]),
        choice("boot.device", "Start from",
               [("SmartPort", "SMARTPORT"), ("Disk II", "DISK2")]),
        check("ethernet.config.enabled", "Set the network address"),
        choice("ethernet.address.mode", "Address",
               [("DHCP", "DHCP"), ("Fixed", "STATIC")]),
    ]),
]

# Text for the Help window of the Control Panels desk accessory.
HELP = (
    "Slot 7 must be Your Card. Speed changes live when accelerated. "
    "Set Fast RAM and acceleration in the boot menu. Motherboard RAM "
    "always mirrors video. Click Keep within 15 seconds of a resolution change.")

# Changing a slot or removing a disk can strand a running GS/OS driver.
READ_ONLY = {
    "vtw.enabled", "vtw.iigs.local_ram", "smartport.ram32.enabled",
    "ethernet.config.enabled", "ethernet.address.mode",
    *(item["key"] for name, rows in PAGES if name == "Slots" for item in rows),
}
