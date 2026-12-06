PYTHON ?= python

.PHONY: disk sim
disk:
	$(PYTHON) tools/build.py

sim: disk
	$(PYTHON) tools/test_sim.py
