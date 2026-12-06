"""Application messages defined in docs/PROTOCOL.md: validation and encoding.

Events are plain dicts such as {"type": "draw", "x1": 0, ...}.
"""

import json
import re

CANVAS_WIDTH = 1280
CANVAS_HEIGHT = 720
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
    if message.get("type") == "draw":
        return _parse_draw(message)
    return None


def encode_message(event):
    return json.dumps(event, separators=(",", ":"))


def _parse_draw(message):
    # Exclusive upper bounds for each integer field.
    limits = {
        "x1": CANVAS_WIDTH, "x2": CANVAS_WIDTH,
        "y1": CANVAS_HEIGHT, "y2": CANVAS_HEIGHT,
        "width": MAX_STROKE_WIDTH + 1,
    }
    draw = {"type": "draw"}
    for field, limit in limits.items():
        value = message.get(field)
        if type(value) is not int or not (0 <= value < limit):
            return None
        draw[field] = value
    color = message.get("color")
    if (
        draw["width"] == 0
        or not isinstance(color, str)
        or not COLOR_PATTERN.fullmatch(color)
    ):
        return None
    draw["color"] = color
    return draw
