"""Applied and undone drawing actions for one room."""

from hit_test import touches


class RoomHistory:
    def __init__(self):
        self._applied = []
        self._undone = []

    @property
    def strokes(self):
        """Visible strokes, in their original drawing order."""
        return tuple(self._visible_strokes().values())

    def _visible_strokes(self):
        # A stroke's position in the action list is its internal ID. Redo
        # restores that position; a new action discards the old redo branch.
        visible = {}
        for index, action in enumerate(self._applied):
            if action["type"] == "stroke":
                visible[index] = action
            else:
                for index_to_erase in action["stroke_ids"]:
                    del visible[index_to_erase]
        return visible

    def add(self, stroke):
        self._record(stroke)

    def erase(self, points, width):
        hit_ids = [
            index for index, stroke in self._visible_strokes().items()
            if touches(stroke, points, width)
        ]
        if not hit_ids:
            return False
        self._record({"type": "erase", "stroke_ids": hit_ids})
        return True

    def _record(self, action):
        self._applied.append(action)
        self._undone.clear()

    def undo(self):
        if not self._applied:
            return False
        self._undone.append(self._applied.pop())
        return True

    def redo(self):
        if not self._undone:
            return None
        action = self._undone.pop()
        self._applied.append(action)
        return action
