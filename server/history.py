"""The two stroke lists for one room. The caller serializes access."""


class RoomHistory:
    def __init__(self):
        self._visible = []
        self._undone = []

    @property
    def strokes(self):
        """Visible strokes, oldest first, for replay on join."""
        return tuple(self._visible)

    def add(self, stroke):
        self._visible.append(stroke)
        self._undone.clear()

    def undo(self):
        if not self._visible:
            return False
        self._undone.append(self._visible.pop())
        return True

    def redo(self):
        if not self._undone:
            return None
        stroke = self._undone.pop()
        self._visible.append(stroke)
        return stroke
