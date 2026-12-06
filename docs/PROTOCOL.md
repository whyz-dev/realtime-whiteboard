# Collaborative Whiteboard Protocol

## 1. Connection

- Transport: TCP
- Protocol: WebSocket (RFC 6455)
- Address: ws://localhost:8080
- Message format: UTF-8 JSON
- Each WebSocket message contains one JSON object.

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
