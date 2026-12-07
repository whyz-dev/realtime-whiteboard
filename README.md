# Realtime Whiteboard

A realtime collaborative whiteboard where several browser tabs join the same room and draw together. Built for a socket programming project.

The server uses only the Python standard library. It opens TCP sockets directly and implements HTTP request parsing and the WebSocket (RFC 6455) handshake and framing by hand. On top of that runs RWP (Realtime Whiteboard Protocol), an application protocol we designed. No third-party packages or frontend build tools are needed.

**Features**

- **Rooms**: Join `room-1` or `room-2`. Each room has its own drawing, and a tab can switch rooms without reconnecting.
- **Live previews**: While you drag, other tabs in the room see the line as it is drawn. Only new points are sent, batched about 30 times per second.
- **Committed strokes and replay**: When you release the pointer, the server saves the stroke to the room's history and sends it to everyone. Joining a room replays its history in order. Strokes longer than 256 points (up to 4096) are sent in chunks and reassembled on arrival.
- **Eraser, Undo and Redo**: The eraser removes every stroke it touches. Undo and Redo act on the room's most recent action, and the result is shown in every tab in the room.

## Running

Requires Python 3.8 or later. Run from the repository folder.

| Platform | Command |
|---|---|
| Linux, macOS | `make run` or `python3 server/server.py` |
| Windows | `py -3 server/server.py` or `python server/server.py` |

1. Open **http://localhost:8080** in two tabs and select `room-1` in both.
2. Drag on the canvas in one tab. The other tab shows the preview as you move, and the stroke is committed when you release.
3. Turn on **Eraser** and drag across a stroke to remove it. Use **Undo** and **Redo** to revert or reapply.
4. Switch one tab to `room-2` to see an empty canvas, then switch back to `room-1` to replay its history.

If port 8080 is in use, run `make run PORT=8765` or add `--port 8765`, then open **http://localhost:8765**. Press `Ctrl+C` to stop the server. History is kept only in memory, so restarting the server resets both rooms.

## Structure and features

![Whiteboard layers](docs/images/architecture.png)

The browser and the server share the same three layers. The **transport** layer handles HTTP and WebSocket. The **connection** layer sends and receives RWP messages. The **app state** layer manages rooms, committed strokes and live previews. The browser uses its built-in HTTP and WebSocket support, while the server implements both itself.

```
realtime-whiteboard/
├── server/
│   ├── server.py              Entry point: bind, listen and accept a TCP socket, one thread per connection
│   ├── protocol/
│   │   ├── http.py            Reading HTTP/1.1 requests and sending responses
│   │   └── websocket.py       WebSocket handshake, frame encoding and decoding, ping and close
│   ├── connection_handler.py  Serves client files, checks Host and Origin, upgrades /ws, runs RWP sessions
│   ├── messages.py            RWP message validation and JSON encoding, splitting and assembling long strokes
│   ├── room_manager.py        Joining rooms, history replay, preview relay, room broadcasts
│   ├── history.py             A room's applied and undone actions (Undo and Redo)
│   └── hit_test.py            Whether an eraser path touches a stroke
├── client/
│   ├── index.html             Toolbar and two canvases (committed strokes, previews)
│   ├── style.css
│   ├── app.js                 Page elements and user events
│   ├── connection.js          WebSocket connection, JSON, routing messages by type
│   ├── room.js                Room list, joining, history replay (rooms, sync_start, sync_end)
│   └── stroke.js              Sending previews, committing and assembling strokes, drawing on the canvases
└── docs/
    └── PROTOCOL.md            RWP message specification
```

- **Server**: Each connection runs on its own thread. `RoomManager` serializes every command under one lock, so every tab in a room receives events in the same order.
- **Client**: Each message is handled in the one module that owns its state. `room.js` receives room messages, and `stroke.js` receives stroke and preview messages.

## Protocol messages

![RWP messages](docs/images/protocol.png)

Every message is a single UTF-8 JSON object with a `type` field, at most 4096 bytes. See **[docs/PROTOCOL.md](docs/PROTOCOL.md)** for the full specification, including field formats, coordinate ranges, and history and ordering rules.

## Communication examples

### Connecting and joining a room

![Connecting and joining a room](docs/images/connect-and-join.png)

The browser asks to upgrade with `GET /ws`, and the server answers `101 Switching Protocols`. From then on, RWP messages travel over the same connection. When a room is selected, the server replays its history as `sync_start`, the room's strokes, then `sync_end`.

### Live preview and committing a stroke

![Live preview and committing a stroke](docs/images/preview-and-stroke.png)

While the pen moves, the server only adds a `preview_id` and relays the preview to the other tabs, without recording it. On release, the server saves the stroke in `RoomHistory` and sends it to everyone, including the sender. Receiving tabs replace the preview that has the same `preview_id` with the committed stroke.

## Team

- **GangJun Jo (조강준)**: Client architecture and implementation (connection, room and stroke modules, canvas rendering), and `RoomManager` design (per-room state, history replay, ordered broadcasts).
- **Seungho Hong (홍승호)**: HTTP/1.1 and WebSocket (RFC 6455) implemented from scratch, RWP message design and specification, and drawing tools (live previews, chunked long strokes, eraser, Undo and Redo).
