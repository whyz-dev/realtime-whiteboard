# Collaborative Whiteboard Protocol

The `bare-bones` starter implements live `draw` broadcasts only. `clear` and
`sync` describe planned behavior; the starter does not store drawing history.

## 1. Connection

- Transport: TCP
- Protocol: WebSocket (RFC 6455)
- Default address: `ws://localhost:8080/ws` (open the page at `http://localhost:8080/`). Both use the same port.
- Message format: UTF-8 JSON
- Each WebSocket message contains one JSON object.
- Starter limit: one unfragmented text frame per message, at most 4096 bytes.

## 2. Canvas

- Width: 1280
- Height: 720
- Origin: top-left (0, 0)

## 3. Message Types

| Type  | Direction       | Description          |
|-------|-----------------|----------------------|
| draw  | Client ↔ Server | Draw a line segment  |
| clear | Client ↔ Server | Clear the canvas     |
| sync  | Server → Client | Send drawing history |

### draw

Coordinates are integer canvas pixels (`0–1279` horizontally, `0–719` vertically).
The starter accepts `#RRGGBB` colors and integer widths from 1 to 32 pixels.

```json
{
    "type": "draw",
    "x1": 100,
    "y1": 100,
    "x2": 120,
    "y2": 120,
    "color": "#000000",
    "width": 3
}
```

### clear

```json
{
    "type": "clear"
}
```

### sync

```json
{
    "type": "sync",
    "history": [
        {
            "type": "draw",
            "x1": 100,
            "y1": 100,
            "x2": 120,
            "y2": 120,
            "color": "#000000",
            "width": 3
        }
    ]
}
```

## 4. Server Behavior

- Accept multiple WebSocket connections.
- Send drawing history to newly connected clients.
- Store received drawing events.
- Broadcast draw and clear messages to all clients,
  including the sender.
- Delete drawing history when receiving clear.
- Process events in a consistent order.

## 5. Client Behavior

- Connect to the server using WebSocket.
- Send draw messages on mouse movement while drawing.
- Send clear messages when the clear button is pressed.
- Render draw and clear events received from the server.
- On sync, clear the local canvas and replay the history.
- Do not render outgoing events before receiving them
  back from the server.
