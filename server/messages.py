"""Application messages defined in docs/PROTOCOL.md: validation and encoding.

Events are plain dicts such as {"type": "join", "room": "room-1"}.
"""

import json
import re

CANVAS_WIDTH = 1280
CANVAS_HEIGHT = 720
MAX_STROKE_POINTS = 256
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
    if kind in ("undo", "redo", "preview_start", "preview_end"):
        return {"type": kind}
    if kind in ("stroke", "preview", "erase"):
        return _parse_path(message, kind)
    return None


def encode_message(event):
    return json.dumps(event, separators=(",", ":"))


def _parse_path(message, kind):
    points = message.get("points")
    width = message.get("width")
    min_points = 1 if kind == "erase" else 2
    if not isinstance(points, list) or not min_points <= len(points) <= MAX_STROKE_POINTS:
        return None
    for point in points:
        if not isinstance(point, list) or len(point) != 2:
            return None
        x, y = point
        if type(x) is not int or not 0 <= x < CANVAS_WIDTH:
            return None
        if type(y) is not int or not 0 <= y < CANVAS_HEIGHT:
            return None
    if type(width) is not int or not 1 <= width <= MAX_STROKE_WIDTH:
        return None
    event = {"type": kind, "points": points, "width": width}
    if kind != "erase":
        color = message.get("color")
        if not isinstance(color, str) or not COLOR_PATTERN.fullmatch(color):
            return None
        event["color"] = color
    return event
