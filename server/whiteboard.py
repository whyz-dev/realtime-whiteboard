"""Whiteboard business logic: who is connected and what each event does.

Independent of sockets and JSON. A client is any object with
send(event) and disconnect(); the controller supplies them.
"""

from threading import Lock


class Whiteboard:
    def __init__(self):
        self._clients = set()
        # One lock for all broadcasts so every client sees events in the same order.
        self._lock = Lock()

    def join(self, client):
        with self._lock:
            self._clients.add(client)

    def leave(self, client):
        with self._lock:
            self._clients.discard(client)

    def handle(self, event):
        """Apply a validated event from a client."""
        if event["type"] == "draw":
            self._broadcast(event)  # Echo to the sender as well.

    def _broadcast(self, event):
        with self._lock:
            for client in tuple(self._clients):
                try:
                    client.send(event)
                except OSError:
                    self._clients.discard(client)
                    client.disconnect()
