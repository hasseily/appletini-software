PYTHON ?= python3
CA65 ?= ca65
LD65 ?= ld65
PLAYER = player.s voices.inc band.inc stage.inc player.cfg build/music.inc
DISKS = Iron-Wire-1MHz.hdv Iron-Wire-33MHz.hdv

.PHONY: all check audio
all: build/1MHz.system build/33MHz.system $(DISKS)

include combo.mk

build/music.inc: compile.py score.py amp.py kit.py ../song_to_phasor/phasor/hardware.py
	mkdir -p build
	$(PYTHON) compile.py $@

build/1MHz.o: $(PLAYER)
	$(CA65) -I build -D FAST=0 -o $@ player.s

build/33MHz.o: $(PLAYER) dsp.inc electric.inc
	$(CA65) -I build -D FAST=1 -o $@ player.s

.PRECIOUS: build/%.system
build/%.system: build/%.o player.cfg
	$(LD65) -C player.cfg -Ln build/$*.lbl -m build/$*.map -o $@ $<

Iron-Wire-%.hdv: build/%.system mkdisk.py ../doom/tools/mkdisk.py ../doom/assets/ProDOS_2_4_3.po
	$(PYTHON) mkdisk.py $< $@

check: all
	$(PYTHON) check.py
	$(PYTHON) sweep.py

audio: all
	$(PYTHON) check.py --full mhz1 --wav
	$(PYTHON) check.py --full vtw33 --wav

.PHONY: mp3
mp3: audio
	for edition in 1MHz 33MHz; do \
		ffmpeg -y -loglevel error -i build/Iron-Wire-$$edition.wav \
		  -metadata title="Iron Wire ($$edition)" -codec:a libmp3lame -b:a 256k \
		  build/Iron-Wire-$$edition.mp3 || exit 1; \
	done
