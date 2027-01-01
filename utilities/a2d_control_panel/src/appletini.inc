;;; Appletini settings, in page order. Assemble twice. Main uses the exact
;;; protocol strings. Aux uses the labels and knows which rows allow edits.
;;; A missing or unrecognized value disables that row.

        PANEL_PAGE "Display"
        PANEL_ROW resolution, "Resolution", "video.resolution", modes
        PANEL_ROW size, "Picture size", "video.size_multiplier", sizes
        PANEL_ROW scanlines, "Scan lines", "video.scanlines", strength
        PANEL_ROW mask, "Pixel mask", "video.pixel_mask", masks
        PANEL_ROW blur, "Blur", "video.blur", strength
        PANEL_ROW glow, "Glow", "video.glow", strength
        PANEL_ROW ghost, "Ghosting", "video.ghosting", strength

        PANEL_PAGE "Video"
        PANEL_ROW output, "Output", "video.output", outputs
        PANEL_ROW mono, "Mono tint", "video.mono.color", tints
        PANEL_ROW decoder, "Color decoder", "video.color.mode", decoders
        PANEL_ROW mix, "DHGR mixed", "video.dhgr.col140m", toggle
        PANEL_ROW video7, "Video-7 mono", "video.video7.monochrome", toggle
        PANEL_ROW bleed, "Dot bleed", "video.dot.bleed", strength

        PANEL_PAGE "Border"
        PANEL_ROW border, "Show border", "video.border.enabled", toggle
        PANEL_ROW color, "Border color", "video.border.color", colors
        PANEL_ROW outside, "Surround", "video.border.outside", backgrounds
        PANEL_ROW bezel, "Show bezel", "video.bezel.visible", toggle
        PANEL_ROW badge, "Format badge", "video.format.badge", toggle
        PANEL_ROW overlay, "Debug overlay", "video.debug.overlay", toggle

        PANEL_PAGE "Levels"
        PANEL_ROW brightness, "Brightness", "video.brightness", bright_levels
        PANEL_ROW black, "Black level", "video.black_level", black_levels
        PANEL_ROW contrast, "Contrast (%)", "video.contrast", contrast_levels
        PANEL_ROW gamma, "Gamma (x100)", "video.gamma", gamma_levels
        PANEL_ROW gs_blend, "640 Blend", "video.iigs.640_blend", toggle

        PANEL_PAGE "Speed"
        PANEL_ROW enabled, "Acceleration", "vtw.enabled", toggle, locked
        PANEL_ROW cpu, "Processor", "vtw.cpu", cpus, locked
        PANEL_ROW speed, "Saved speed", "vtw.speed", presets
        PANEL_ROW turbo, "Allow turbo", "vtw.turbo.enabled", toggle, locked
        PANEL_ROW gs_ram, "Fast RAM", "vtw.iigs.local_ram", ram_sizes, locked
        PANEL_ROW gs_speed, "Saved speed", "vtw.iigs.speed", gs_presets
        PANEL_ROW mirror, "Mirror next boot", "vtw.iigs.video_mirror", toggle

        PANEL_PAGE "Slots"
        PANEL_ROW slot1, "1   Uthernet II", "ethernet.slot1.enabled", toggle, locked
        PANEL_ROW print, "1   Printer", "printing.ssc.enabled", toggle, locked
        PANEL_ROW slot2, "2   Card", "slot2.card", slot2_cards, locked
        PANEL_ROW slot4, "4   Phasor", "phasor.slot4.enabled", toggle, locked
        PANEL_ROW slot5, "5   Processor", "applicard.slot5.enabled", toggle, locked
        PANEL_ROW coproc, "     Type", "slot5.processor", processors, locked
        PANEL_ROW slot6, "6   Disk II", "disk2.slot6.enabled", toggle, locked

        PANEL_PAGE "Devices"
        PANEL_ROW mouse, "USB mouse (%)", "mouse.sensitivity", sensitivities
        PANEL_ROW clock, "No-slot clock", "clock.enabled", toggle
        PANEL_ROW ramdisk, "32 MB RAM disk", "smartport.ram32.enabled", toggle, locked
        PANEL_ROW stream, "USB video", "usb.sdd.stream.enabled", toggle
        PANEL_ROW activity, "Disk II activity", "disk2.activity.visible", toggle
        PANEL_ROW disk_volume, "Disk II sound", "disk2.sound.volume", volumes

        PANEL_PAGE "Sound"
        PANEL_ROW volume, "Phasor volume", "phasor.volume", levels
        PANEL_ROW bass, "Bass", "phasor.eq.bass", levels
        PANEL_ROW middle, "Middle", "phasor.eq.mid", levels
        PANEL_ROW treble, "Treble", "phasor.eq.treble", levels
        PANEL_ROW psg, "Sound chip", "phasor.psg.mode", chips
        PANEL_ROW mb, "Mockingboard only", "phasor.mockingboard.only", toggle

        PANEL_PAGE "Speech"
        PANEL_ROW speech, "Volume (dB)", "phasor.ssi.volume_db", speech_levels
        PANEL_ROW voice1, "Chip 1 pan", "phasor.ssi.pan.0", pans
        PANEL_ROW voice2, "Chip 2 pan", "phasor.ssi.pan.1", pans

        PANEL_PAGE "Pan 1-2"
        PANEL_ROW pan1, "Chip 1 voice A", "phasor.pan.1", pans
        PANEL_ROW pan2, "Chip 1 voice B", "phasor.pan.2", pans
        PANEL_ROW pan3, "Chip 1 voice C", "phasor.pan.3", pans
        PANEL_ROW pan4, "Chip 2 voice A", "phasor.pan.4", pans
        PANEL_ROW pan5, "Chip 2 voice B", "phasor.pan.5", pans
        PANEL_ROW pan6, "Chip 2 voice C", "phasor.pan.6", pans

        PANEL_PAGE "Pan 3-4"
        PANEL_ROW pan7, "Chip 3 voice A", "phasor.pan.7", pans
        PANEL_ROW pan8, "Chip 3 voice B", "phasor.pan.8", pans
        PANEL_ROW pan9, "Chip 3 voice C", "phasor.pan.9", pans
        PANEL_ROW pan10, "Chip 4 voice A", "phasor.pan.10", pans
        PANEL_ROW pan11, "Chip 4 voice B", "phasor.pan.11", pans
        PANEL_ROW pan12, "Chip 4 voice C", "phasor.pan.12", pans

        PANEL_PAGE "Gamepads"
        PANEL_ROW player1, "Player 1", "slot2.player1.device", devices
        PANEL_ROW player2, "Player 2", "slot2.player2.device", devices
        PANEL_ROW player3, "Player 3", "slot2.player3.device", devices
        PANEL_ROW player4, "Player 4", "slot2.player4.device", devices

        PANEL_PAGE "Startup"
        PANEL_ROW timeout, "Boot menu", "boot.menu.seconds", delays
        PANEL_ROW boot, "Start from", "boot.device", boots
        PANEL_ROW network, "Set address", "ethernet.config.enabled", toggle, locked
        PANEL_ROW address, "Address mode", "ethernet.address.mode", addresses, locked

;;; Each choice list ends in a zero length. Short numbers and names that
;;; already read well use the same string in both banks.

toggle: VALUE "OFF", "Off"
        VALUE "ON", "On"
        .byte   0
modes:  VALUE "1024x768"
        VALUE "1200x800"
        VALUE "1280x1024"
        VALUE "1360x768"
        VALUE "1680x1050"
        VALUE "1920x1080"
        .byte   0
sizes:  VALUE "1", "1x"
        VALUE "2", "2x"
        VALUE "max", "Largest"
        .byte   0
strength:
        VALUE "OFF", "Off"
        VALUE "LIGHT", "Light"
        VALUE "MEDIUM", "Medium"
        VALUE "STRONG", "Strong"
        .byte   0
masks:  VALUE "OFF", "Off"
        VALUE "APERTURE", "Aperture"
        VALUE "SHADOW", "Shadow"
        VALUE "LCD"
        VALUE "DOT", "Dot"
        .byte   0
outputs:
        VALUE "COLOR", "Color"
        VALUE "MONOCHROME", "Monochrome"
        .byte   0
tints:  VALUE "WHITE", "White"
        VALUE "GREEN", "Green"
        VALUE "AMBER", "Amber"
        .byte   0
decoders:
        VALUE "COMPOSITE_MONITOR", "Composite"
        VALUE "IDEALIZED", "Idealized"
        VALUE "RGB"
        VALUE "COLOR_TV", "Color TV"
        VALUE "PAL_ACCURATE_COMPOSITE", "PAL monitor"
        VALUE "PAL_ACCURATE_TV", "PAL TV"
        .byte   0
colors: VALUE "0", "Black"
        VALUE "1", "Deep red"
        VALUE "2", "Dark blue"
        VALUE "3", "Purple"
        VALUE "4", "Dark green"
        VALUE "5", "Dark gray"
        VALUE "6", "Medium blue"
        VALUE "7", "Light blue"
        VALUE "8", "Brown"
        VALUE "9", "Orange"
        VALUE "10", "Light gray"
        VALUE "11", "Pink"
        VALUE "12", "Green"
        VALUE "13", "Yellow"
        VALUE "14", "Aqua"
        VALUE "15", "White"
        .byte   0
backgrounds:
        VALUE "FLOOD", "Border color"
        VALUE "BEZEL", "Bezel"
        .byte   0
cpus:   VALUE "65C02"
        VALUE "65816"
        .byte   0
;;; Speed indices match the protocol IDs. Main steps in menu order.
presets:
        VALUE "0", "1 MHz"
        VALUE "1", "2.6 MHz"
        VALUE "2", "3.6 MHz"
        VALUE "3", "7 MHz"
        VALUE "4", "13 MHz"
        VALUE "5", "26 MHz"
        VALUE "6", "33 MHz"
        VALUE "7", "TURBO"
        VALUE "8", "66.67 MHz"
        VALUE "CUSTOM", "Custom"
        .byte   0
gs_presets:
        VALUE "0", "TURBO"
        VALUE "1", "1 MHz"
        VALUE "2", "2.8 MHz"
        VALUE "3", "7 MHz"
        VALUE "4", "14 MHz"
        VALUE "5", "28 MHz"
        VALUE "6", "33 MHz"
        VALUE "7", "44.4 MHz"
        VALUE "8", "66.67 MHz"
        VALUE "9", "2.6 MHz (Stock)"
        .byte   0
ram_sizes:
        VALUE "8", "8 MB"
        VALUE "14", "14 MB"
        VALUE "motherboard", "Motherboard"
        .byte   0
slot2_cards:
        VALUE "OFF", "Empty"
        VALUE "MOUSE", "Mouse"
        VALUE "FOUR_PLAY", "4Play"
        VALUE "SNES_MAX", "SNES MAX"
        VALUE "PHASOR", "Phasor"
        .byte   0
processors:
        VALUE "Z80", "Z80 Appli-Card"
        VALUE "AD8088"
        VALUE "TRANSPORTER", "PC Transporter"
        .byte   0
sensitivities:
        VALUE "3"
        VALUE "5"
        VALUE "8"
        VALUE "12"
        VALUE "18"
        VALUE "25"
        VALUE "35"
        VALUE "50"
        VALUE "65"
        VALUE "80"
        VALUE "90"
        VALUE "100"
        VALUE "112"
        VALUE "125"
        VALUE "137"
        VALUE "150"
        .byte   0
chips:  VALUE "AY8913", "AY-3-8913"
        VALUE "YM2149", "YM-2149"
        .byte   0
devices:
        VALUE "AUTO", "Automatic"
        .repeat 8, i
        VALUE .sprintf("%d", i+1), .sprintf("USB %d", i+1)
        .endrepeat
        VALUE "OFF", "Off"
        .byte   0
delays: VALUE "3", "3 seconds"
        VALUE "5", "5 seconds"
        VALUE "MENU", "Open menu"
        VALUE "UNLIMITED", "Wait for key"
        .byte   0
boots:  VALUE "SMARTPORT", "SmartPort"
        VALUE "DISK2", "Disk II"
        .byte   0
addresses:
        VALUE "DHCP"
        VALUE "STATIC", "Fixed"
        .byte   0
pans:   VALUE "0", "Left"
        .repeat 14, i
        VALUE .sprintf("%d", i+1)
        .endrepeat
        VALUE "15", "Right"
        .byte   0
volumes:
        VALUE "0", "Off"
        .repeat 10, i
        VALUE .sprintf("%d", i+1)
        .endrepeat
        .byte   0
levels:
        .repeat 17, i
        VALUE .sprintf("%d", i-8)
        .endrepeat
        .byte   0
speech_levels:
        .repeat 11, i
        VALUE .sprintf("%d", i-5)
        .endrepeat
        .byte   0
bright_levels:
        .repeat 41, i
        VALUE .sprintf("%d", i*5-100)
        .endrepeat
        .byte   0
black_levels:
        .repeat 51, i
        VALUE .sprintf("%d", i-25)
        .endrepeat
        .byte   0
contrast_levels:
        .repeat 41, i
        VALUE .sprintf("%d", i*5)
        .endrepeat
        .byte   0
gamma_levels:
        .repeat 41, i
        VALUE .sprintf("%d", i*5+50)
        .endrepeat
        .byte   0
