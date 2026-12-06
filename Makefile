PYTHON ?= python3
PORT ?= 8080

.PHONY: run
run:
	$(PYTHON) server/server.py --port $(PORT)
