# Realtime Whiteboard

A draw-only starter for the socket programming project. Two browser tabs can draw on the same canvas. No third-party packages or frontend build are needed.

## Run and demo

From this repository folder, with Python 3 installed:

- **Linux:** `make run` (or `python3 server/server.py` without Make).
- **Windows:** `py -3 server/server.py` in PowerShell or Command Prompt (or `python server/server.py` if it runs Python 3). No Make needed.

Open **http://localhost:8080** in two tabs. Wait for **Connected** in both, then drag on the canvas in either tab. The same stroke should appear in both. Press `Ctrl+C` in the terminal to stop the server.

If port 8080 is in use, run `make run PORT=8765` or add `--port 8765` to the Python command, then open **http://localhost:8765** instead.

## How it works

- The server is split into layers:
  - [`server/server.py`](server/server.py) is the entry point. It opens a loopback TCP listening socket with `bind`, `listen`, and `accept` and gives each connection its own thread.
  - [`server/controller.py`](server/controller.py) routes each request: it serves the client files, checks Host and Origin, upgrades `/ws` to WebSocket, and passes messages to the whiteboard.
  - [`server/protocol/`](server/protocol/) holds the transport protocols: HTTP request parsing and WebSocket handshake, framing, ping and close. They know nothing about the whiteboard.
  - [`server/messages.py`](server/messages.py) validates and encodes the JSON messages defined in [`docs/PROTOCOL.md`](docs/PROTOCOL.md).
  - [`server/whiteboard.py`](server/whiteboard.py) is the business logic: it tracks connected clients and broadcasts each `draw` to all of them, including the sender. One lock keeps broadcasts in the same order for every client.
- [`client/index.html`](client/index.html) is the page markup, [`client/style.css`](client/style.css) its styles, and [`client/app.js`](client/app.js) the client logic: it uses the browser's native WebSocket API and draws only what the server sends back. The server serves only these three files.
- [`docs/PROTOCOL.md`](docs/PROTOCOL.md) is the shared client/server contract. Clear and history sync are planned, not implemented. A new or refreshed tab starts blank. The starter is for local demos, not public deployment.

## Team and planned responsibilities

Replace the placeholders here and in the source files before submitting, and update this list to show who did what.

- **[Your name]** — server, TCP/WebSocket handling, and message broadcast.
- **[Partner name]** — browser client, canvas input, and rendering.

Use dedicated `feature/<name>` branches for follow-up features. Work touching both sides, such as clear or history sync, can be split by feature ownership instead.
