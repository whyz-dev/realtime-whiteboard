"""Room membership, history replay, and ordered broadcasts. No sockets or JSON."""

from threading import Lock

from history import RoomHistory

ROOMS = ("room-1", "room-2")


class RoomManager:
    def __init__(self):
        self._rooms = {name: RoomHistory() for name in ROOMS}
        self._clients = {}  # client -> room name, or None before joining
        self._previews = {}  # client -> (room, preview_id), even if a send fails
        self._next_preview_id = 1
        # One lock keeps joining, replay, and live room events in server order.
        self._lock = Lock()

    def connect(self, client):
        with self._lock:
            self._clients[client] = None
            self._send(client, {"type": "rooms", "rooms": list(ROOMS)})

    def leave(self, client):
        with self._lock:
            self._clients.pop(client, None)
            self._end_preview(client)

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
                active = self._previews.pop(client, None)
                if active is not None:
                    event = {**event, "preview_id": active[1]}
                self._broadcast(room, event)
            elif kind == "preview_start":
                self._start_preview(client, room, event)
            elif kind == "preview_points" and client in self._previews:
                _, preview_id = self._previews[client]
                self._broadcast(room, {**event, "preview_id": preview_id}, skip=client)
            elif kind == "preview_end":
                self._end_preview(client)
            elif kind == "erase" and history.erase(event["points"], event["width"]):
                self._sync_room(room)
            elif kind == "undo" and history.undo():
                self._sync_room(room)
            elif kind == "redo" and history.redo():
                self._sync_room(room)

    def _join_room(self, client, room):
        if room not in self._rooms:
            return
        self._end_preview(client)
        self._clients[client] = room
        self._send_history(client, room, self._rooms[room].strokes)

    def _sync_room(self, room):
        strokes = self._rooms[room].strokes
        for client, joined_room in tuple(self._clients.items()):
            if joined_room == room:
                self._send_history(client, room, strokes)

    def _send_history(self, client, room, strokes):
        if not self._send(client, {"type": "sync_start", "room": room}):
            return
        for stroke in strokes:
            if not self._send(client, stroke):
                return
        self._send(client, {"type": "sync_end", "room": room})

    def _start_preview(self, client, room, event):
        if client in self._previews:
            return
        preview_id = self._next_preview_id
        self._next_preview_id += 1
        self._previews[client] = (room, preview_id)
        self._broadcast(room, {**event, "preview_id": preview_id}, skip=client)

    def _end_preview(self, client):
        active = self._previews.pop(client, None)
        if active is not None:
            room, preview_id = active
            self._broadcast(room, {"type": "preview_end", "preview_id": preview_id}, skip=client)

    def _broadcast(self, room, event, skip=None):
        for client, joined_room in tuple(self._clients.items()):
            if joined_room == room and client is not skip:
                self._send(client, event)

    def _send(self, client, event):
        try:
            client.send(event)
            return True
        except OSError:
            self._clients.pop(client, None)
            client.disconnect()
            return False
