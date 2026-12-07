# Collaborative Whiteboard Protocol: Rooms

This is the contract for rooms and live stroke previews. The browser and server can be developed separately against these messages.

## Connection

- WebSocket (RFC 6455) over TCP at `ws://localhost:8080/ws` by default. Use `wss://` if the page is served over HTTPS.
- Each message is a single, unfragmented UTF-8 JSON object, at most 4096 bytes.
- A connection starts outside any room. It can switch rooms without reconnecting.

## Messages

Every message has a `type`. The other fields of each type are listed below. `points` is a list of `[x, y]` pairs, `color` is `#RRGGBB`, and `width` is an integer `1–32`.

### Rooms

| Type | Direction | Fields | Meaning |
|---|---|---|---|
| `rooms` | Server → client | `rooms`: list of room names | Fixed list offered after connecting. |
| `join` | Client → server | `room`: room name | Select or switch to a known room. |
| `sync_start` | Server → client | `room` | Clear the local canvas and begin reading the room's visible history. |
| `sync_end` | Server → client | `room` | Replay finished. |

Example: `{"type":"join","room":"room-1"}`

### Strokes

| Type | Direction | Fields | Meaning |
|---|---|---|---|
| `stroke` | Both ways | `points` (2–256), `color`, `width`; from the server also `preview_id` | Send a completed pen stroke with up to 256 points. |
| `stroke_begin` | Both ways | `color`, `width`; from the server also `preview_id` | Start sending one completed long pen stroke. |
| `stroke_points` | Both ways | `points` (1–256) | Append a batch of points to that stroke. |
| `stroke_end` | Both ways | none | Finish the stroke. Only now is it saved or drawn on the confirmed canvas. |

Example: `{"type":"stroke_points","points":[[100,100],[110,104]]}`

### Erasing and history

| Type | Direction | Fields | Meaning |
|---|---|---|---|
| `erase` | Client → server | `points` (1–256), `width` | Remove every visible stroke touched by the completed eraser gesture. |
| `undo` | Client → server | none | Undo the room's most recent drawing or erasing action. |
| `redo` | Client → server | none | Reapply the most recently undone action. |

Example: `{"type":"erase","points":[[100,100]],"width":12}`

### Live previews

| Type | Direction | Fields | Meaning |
|---|---|---|---|
| `preview_start` | Both ways | `color`, `width`; from the server also `preview_id` | Begin an unfinished drag with its brush settings. The server adds a `preview_id` for other clients. |
| `preview_points` | Both ways | `points` (1–256); from the server also `preview_id` | Append new points to the preview. The server adds the same `preview_id`. |
| `preview_end` | Both ways | none; from the server `preview_id` | Discard an unfinished drag. The server adds the `preview_id` being removed. |

Example: `{"type":"preview_start","color":"#000000","width":3}`

A `stroke` describes one completed drag:

```json
{
  "type": "stroke",
  "points": [[100, 100], [110, 104], [120, 110]],
  "color": "#000000",
  "width": 3
}
```

- A single `stroke` contains 2–256 `[x, y]` pairs. Coordinates are integer pixels: `x` is `0–1279`, `y` is `0–719`, and `(0, 0)` is the upper-left of the canvas. `color` is `#RRGGBB` and `width` is an integer `1–32`.
- A longer pen stroke uses `stroke_begin`, consecutive `stroke_points` batches, then `stroke_end`, preserving up to 4096 captured points in order. These batches are sent on release, not while dragging. An overlong drag is cancelled rather than silently thinned. Invalid or interrupted batches never create a partial history entry.
- The server sends the same format to the room, including the sender. A long stroke is still one history action. Eraser paths stay capped at 256 points and may be thinned during a long gesture.

## Live previews

- The drawing tab previews locally without waiting for the server. As the pointer moves, it sends only new points in batches, at most about 30 times per second. Holding still sends no updates once pending points are sent.
- The server assigns each drag a `preview_id` and relays previews only to other tabs in the room. Receivers append points in order for IDs they saw start, up to the same 4096-point cap as a finished stroke. A tab joining mid-drag still waits for the finished stroke.
- On release, the server includes the `preview_id` in `stroke` (short) or `stroke_begin` (long) so other tabs can replace the temporary preview once the stroke is complete. The ID is not stored in history. Cancelling, switching rooms, or disconnecting instead broadcasts `preview_end`. Previews never enter room history. Erasing only shows a local guide; it sends no preview messages.

## Room history and ordering

- Each room keeps a list of applied actions and a stack of undone actions. One pen drag or one successful erase is one action. Undo and Redo move actions between the two lists. A new action clears the redo stack.
- `erase` accepts 1–256 points (one point is a click or tap) and the same width range as a pen stroke. It removes whole strokes whose paths overlap the eraser, counting the radii of both tools. Missing every stroke does not add to history. Undo restores all strokes from that erase in their original drawing order; Redo removes the same group again.
- History belongs to the room, not to individual users. It survives an empty room but is only kept in memory, so restarting the server resets it.
- Joining sends `sync_start`, each visible stroke in its usual single-message or chunked format (oldest first), then `sync_end`. After a successful erase, undo, or redo, the server sends the same replay to everyone in the room. Room events do not interleave with a replay. Clients ignore replays for a room they are leaving.
- Committed stroke and history events go only to clients in that room, in server order, including the sender. Before joining, drawing and history commands have no effect. An unknown room, invalid message, or undo/redo with nothing to move has no effect.

The draw-only `draw` and planned `clear` messages are not part of this version.
