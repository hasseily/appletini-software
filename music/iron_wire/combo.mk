# WIRE.SYSTEM loads one of the two ordinary releases and stays resident
# below the players so Esc can return to the selector.
EDITIONS = build/1MHz.system build/33MHz.system
all: Iron-Wire.hdv

build/menu.inc: menu_data.py $(EDITIONS)
	$(PYTHON) menu_data.py $(EDITIONS) $@

build/menu.system: menu.s build/menu.inc
	$(CA65) -I build -o build/menu.o menu.s
	$(LD65) -t none -Ln build/menu.lbl -o $@ build/menu.o

Iron-Wire.hdv: build/menu.system $(EDITIONS) mkdisk.py ../doom/tools/mkdisk.py ../doom/assets/ProDOS_2_4_3.po
	$(PYTHON) mkdisk.py $< $@ --editions $(EDITIONS)

.PHONY: check-menu
check: check-menu
check-menu: Iron-Wire.hdv
	$(PYTHON) check_menu.py
