# Windows has the py launcher rather than python3. Override with PYTHON=...
ifeq ($(OS),Windows_NT)
PYTHON ?= py -3
else
PYTHON ?= python3
endif
PORT ?= 8080

.PHONY: run
run:
	$(PYTHON) server/server.py --port $(PORT)
