"""Application messages defined in docs/PROTOCOL.md: validation and encoding.

Events are plain dicts such as {"type": "join", "room": "room-1"}.
"""

import json
import re

CANVAS_WIDTH = 1280
CANVAS_HEIGHT = 720
MAX_BATCH_POINTS = 256
MAX_STROKE_POINTS = 4096
MAX_STROKE_WIDTH = 32
COLOR_PATTERN = re.compile(r"#[0-9a-fA-F]{6}")


def parse_message(text):
    """Return a validated event, or None if the message is invalid or unknown."""
    try:
        message = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if not isinstance(message, dict):
        return None
    kind = message.get("type")
    if kind == "join" and isinstance(message.get("room"), str):
        return {"type": "join", "room": message["room"]}
    if kind in ("undo", "redo", "preview_end", "stroke_end"):
        return {"type": kind}
    if kind in ("stroke_begin", "preview_start"):
        return _parse_brush(message, kind)
    if kind in ("stroke", "erase", "stroke_points", "preview_points"):
        return _parse_path(message, kind)
    return None


def encode_message(event):
    return json.dumps(event, separators=(",", ":"))


def wire_messages(event):
    """Fit a completed stroke into bounded messages, without changing history."""
    if event["type"] != "stroke" or len(event["points"]) <= MAX_BATCH_POINTS:
        yield event
        return

    begin = {"type": "stroke_begin", "color": event["color"], "width": event["width"]}
    if "preview_id" in event:
        begin["preview_id"] = event["preview_id"]
    yield begin
    points = event["points"]
    for start in range(0, len(points), MAX_BATCH_POINTS):
        yield {"type": "stroke_points", "points": points[start:start + MAX_BATCH_POINTS]}
    yield {"type": "stroke_end"}


class StrokeUpload:
    """Assemble at most one unfinished stroke upload per connection."""

    def __init__(self):
        self._stroke = None

    def consume_event(self, event):
        """Pass through ordinary events and assemble stroke chunks into one event.

        Return None when there is nothing to forward.
        """
        kind = event["type"] if event is not None else None
        if kind == "stroke_begin":
            self._stroke = {**event, "type": "stroke", "points": []}
            return None
        if kind == "stroke_points":
            if self._stroke is None:
                return None
            points = self._stroke["points"]
            if len(points) + len(event["points"]) > MAX_STROKE_POINTS:
                self._stroke = None
                return {"type": "preview_end"}
            points.extend(event["points"])
            return None

        # Clear the pending upload. Only stroke_end can turn it into a stroke.
        stroke = self._stroke
        self._stroke = None
        if kind == "stroke_end":
            if stroke is None:
                return None
            return stroke if len(stroke["points"]) >= 2 else {"type": "preview_end"}
        if event is None and stroke is not None:
            return {"type": "preview_end"}
        return event


def _parse_path(message, kind):
    points = message.get("points")
    min_points = 2 if kind == "stroke" else 1
    if not isinstance(points, list) or not min_points <= len(points) <= MAX_BATCH_POINTS:
        return None
    for point in points:
        if not isinstance(point, list) or len(point) != 2:
            return None
        x, y = point
        if type(x) is not int or not 0 <= x < CANVAS_WIDTH:
            return None
        if type(y) is not int or not 0 <= y < CANVAS_HEIGHT:
            return None
    if kind in ("stroke_points", "preview_points"):
        return {"type": kind, "points": points}
    event = _parse_brush(message, kind)
    if event is not None:
        event["points"] = points
    return event


def _parse_brush(message, kind):
    width = message.get("width")
    if type(width) is not int or not 1 <= width <= MAX_STROKE_WIDTH:
        return None
    event = {"type": kind, "width": width}
    if kind != "erase":
        color = message.get("color")
        if not isinstance(color, str) or not COLOR_PATTERN.fullmatch(color):
            return None
        event["color"] = color
    return event
