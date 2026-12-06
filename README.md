# Realtime Whiteboard

A collaborative whiteboard for the socket programming project. Choose one of two rooms and share strokes, Undo, and Redo with others in that room. No third-party packages or frontend build are needed.

## Run and demo

From this repository folder, with Python 3.8 or later installed:

- **Linux:** `make run` (or `python3 server/server.py` without Make).
- **Windows:** `py -3 server/server.py` in PowerShell or Command Prompt (or `python server/server.py` if it runs Python 3). No Make needed.

1. Open **http://localhost:8080** in two tabs and select `room-1` in both.
2. Drag on the canvas in one tab. Both tabs see the preview as you move; the stroke enters history only when you release the pointer.
3. Toggle **Eraser** and click or drag across a stroke. Releasing removes the entire touched stroke. If one drag touches several strokes, **Undo** and **Redo** restore or remove the group together.
4. Switch one tab to `room-2` to see that its canvas is independent, then switch back to replay `room-1`.

History stays in memory when everyone leaves a room. Press `Ctrl+C` to stop the server; restarting it resets both rooms.

If port 8080 is in use, run `make run PORT=8765` or add `--port 8765` to the Python command, then open **http://localhost:8765** instead.

## How it works

- The server is split into layers:
  - [`server/server.py`](server/server.py) is the entry point. It opens a loopback TCP listening socket with `bind`, `listen`, and `accept` and gives each connection its own thread.
  - [`server/controller.py`](server/controller.py) routes each request: it serves the client files, checks Host and Origin, upgrades `/ws` to WebSocket, and passes messages to the whiteboard.
  - [`server/protocol/`](server/protocol/) holds the transport protocols: HTTP request parsing and WebSocket handshake, framing, ping and close. They know nothing about the whiteboard.
  - [`server/messages.py`](server/messages.py) validates and encodes the JSON messages defined in [`docs/PROTOCOL.md`](docs/PROTOCOL.md).
  - [`server/whiteboard.py`](server/whiteboard.py) tracks room membership, replays history on join, and broadcasts room events in order. [`server/history.py`](server/history.py) holds the room's applied and undone actions.
- [`client/index.html`](client/index.html) is the markup, [`client/style.css`](client/style.css) the styles, and [`client/app.js`](client/app.js) the browser logic. The client keeps its temporary preview separate from the confirmed strokes it receives from the server.
- [`docs/PROTOCOL.md`](docs/PROTOCOL.md) defines the messages shared by both sides. The starter is for small demos, not public deployment.

## Team and planned responsibilities

Replace the placeholders here and in the source files before submitting, and update this list to show who did what.

- **[Your name]** — server, TCP/WebSocket handling, and message broadcast.
- **[Partner name]** — browser client, canvas input, and rendering.

Branch from the same rooms baseline for follow-up work. Keep server work in `server/` and browser work in `client/` where possible. Both sides can use `docs/PROTOCOL.md` without needing to follow changes to the other implementation. Agree on any new messages or changed behavior before either side starts implementing them.
