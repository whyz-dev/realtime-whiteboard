# Collaborative Whiteboard Protocol: Rooms

This is the contract for rooms and live stroke previews. The browser and server can be developed separately against these messages.

## Connection

- WebSocket (RFC 6455) over TCP at `ws://localhost:8080/ws` by default. Use `wss://` if the page is served over HTTPS.
- Each message is a single, unfragmented UTF-8 JSON object, at most 4096 bytes.
- A connection starts outside any room. It can switch rooms without reconnecting.

## Messages

| Direction | Example | Meaning |
|---|---|---|
| Server → client | `{"type":"rooms","rooms":["room-1","room-2"]}` | Fixed list offered after connecting. |
| Client → server | `{"type":"join","room":"room-1"}` | Select or switch to a known room. |
| Server → client | `{"type":"sync_start","room":"room-1"}` | Clear the local canvas and begin reading the room's visible history. |
| Both ways | See `stroke` below | Client submits a completed drag. Server sends a stroke for live drawing, redo, or history replay. |
| Server → client | `{"type":"sync_end","room":"room-1"}` | Replay finished; drawing and history controls can be used. |
| Both ways | `{"type":"undo"}` | Client requests undo. Server tells the room to remove its most recent visible stroke. |
| Client → server | `{"type":"redo"}` | Restore the most recently undone stroke. The server broadcasts it as `stroke`. |
| Both ways | `{"type":"preview_start"}` | Begin an unfinished drag. The server adds a `preview_id` for other clients. |
| Both ways | `{"type":"preview","points":[[100,100],[110,104]],"color":"#000000","width":3}` | Replace the previous preview with the full bounded snapshot. The server adds the same `preview_id`. |
| Both ways | `{"type":"preview_end"}` | Discard an unfinished drag. The server adds the `preview_id` being removed. |

A `stroke` describes one completed drag:

```json
{
  "type": "stroke",
  "points": [[100, 100], [110, 104], [120, 110]],
  "color": "#000000",
  "width": 3
}
```

- `points` contains 2–256 `[x, y]` pairs. Coordinates are integer pixels: `x` is `0–1279`, `y` is `0–719`, and `(0, 0)` is the upper-left of the canvas.
- `color` is `#RRGGBB` and `width` is an integer `1–32`. The point limit keeps even a maximum-size stroke below the WebSocket message limit. The browser may downsample long drags before sending.
- The official stroke is submitted on release and rendered from the server's broadcast, including in the sender's tab.

## Live previews

- The drawing tab previews locally without waiting for the server. As the pointer moves, it sends a snapshot at most about 30 times per second. Holding still does not send ongoing updates.
- The server assigns each drag a `preview_id` and relays preview messages only to other tabs in the room. Receivers only render snapshots for IDs they saw start. A tab joining mid-drag therefore waits for the finished stroke.
- On release, the server broadcasts the finished `stroke` with its `preview_id` so other tabs can replace the temporary preview. The ID is not stored in history. Cancelling, switching rooms, or disconnecting instead broadcasts `preview_end`. Previews never enter room history.

## Room history and ordering

- Each room has a list of visible strokes and a stack of undone strokes. Undo moves the last visible stroke to the redo stack. Redo moves the top of that stack back to the visible list. Submitting a new stroke clears the redo stack.
- History belongs to the room, not to individual users. It survives an empty room but is only kept in memory, so restarting the server resets it.
- Joining sends `sync_start`, one `stroke` message per visible stroke (oldest first), then `sync_end`. Replay uses multiple messages so the full history does not have to fit in one WebSocket frame. Room events do not interleave with this replay for the joining client.
- Committed stroke and history events go only to clients in that room, in server order, including the sender. Before joining, drawing and history commands have no effect. An unknown room, invalid message, or undo/redo with nothing to move has no effect.

The draw-only `draw` and planned `clear` messages are not part of this version.
