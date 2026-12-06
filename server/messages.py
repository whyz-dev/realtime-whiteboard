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
    if kind in ("stroke", "preview"):
        return _parse_stroke(message)
    return None


def encode_message(event):
    return json.dumps(event, separators=(",", ":"))


def _parse_stroke(message):
    points = message.get("points")
    width = message.get("width")
    color = message.get("color")
    if not isinstance(points, list) or not 2 <= len(points) <= MAX_STROKE_POINTS:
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
    if not isinstance(color, str) or not COLOR_PATTERN.fullmatch(color):
        return None
    return {"type": message["type"], "points": points, "color": color, "width": width}
