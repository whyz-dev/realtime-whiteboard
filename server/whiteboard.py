"""Room membership, history replay, and ordered broadcasts. No sockets or JSON."""

from threading import Lock

from history import RoomHistory

ROOMS = ("room-1", "room-2")


class Whiteboard:
    def __init__(self):
        self._rooms = {name: RoomHistory() for name in ROOMS}
        self._clients = {}  # client -> room name, or None before joining
        # One lock keeps joining, replay, and live room events in server order.
        self._lock = Lock()

    def connect(self, client):
        with self._lock:
            self._clients[client] = None
            self._send(client, {"type": "rooms", "rooms": list(ROOMS)})

    def leave(self, client):
        with self._lock:
            self._clients.pop(client, None)

    def handle(self, client, event):
        """Apply a validated command from one connected client."""
        with self._lock:
            if client not in self._clients:
                return
            kind = event["type"]
            if kind == "join":
                self._join_room(client, event["room"])
                return

            room = self._clients[client]
            if room is None:
                return
            history = self._rooms[room]
            if kind == "stroke":
                history.add(event)
                self._broadcast(room, event)
            elif kind == "undo" and history.undo():
                self._broadcast(room, {"type": "undo"})
            elif kind == "redo":
                stroke = history.redo()
                if stroke is not None:
                    self._broadcast(room, stroke)

    def _join_room(self, client, room):
        if room not in self._rooms:
            return
        self._clients[client] = room
        if not self._send(client, {"type": "sync_start", "room": room}):
            return
        for stroke in self._rooms[room].strokes:
            if not self._send(client, stroke):
                return
        self._send(client, {"type": "sync_end", "room": room})

    def _broadcast(self, room, event):
        for client, joined_room in tuple(self._clients.items()):
            if joined_room == room:
                self._send(client, event)

    def _send(self, client, event):
        try:
            client.send(event)
            return True
        except OSError:
            self._clients.pop(client, None)
            client.disconnect()
            return False
