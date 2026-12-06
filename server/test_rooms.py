import unittest

from messages import MAX_STROKE_POINTS, encode_message, parse_message
from protocol.websocket import MAX_MESSAGE
from whiteboard import Whiteboard


def stroke(x):
    return {"type": "stroke", "points": [[x, 10], [x, 20]], "color": "#000000", "width": 3}


class Client:
    def __init__(self):
        self.events = []

    def send(self, event):
        self.events.append(event)

    def disconnect(self):
        pass


class RoomsTest(unittest.TestCase):
    def setUp(self):
        self.board = Whiteboard()

    def connect(self):
        client = Client()
        self.board.connect(client)
        self.assertEqual(client.events.pop(), {"type": "rooms", "rooms": ["room-1", "room-2"]})
        return client

    def join(self, client, room):
        self.board.handle(client, {"type": "join", "room": room})

    def test_isolation_and_switch_replay(self):
        first, second = self.connect(), self.connect()
        self.join(first, "room-1")
        self.join(second, "room-2")
        first.events.clear()
        second.events.clear()

        event = stroke(10)
        self.board.handle(first, event)
        self.assertEqual(first.events, [event])
        self.assertEqual(second.events, [])

        self.join(second, "room-1")
        self.assertEqual(second.events, [
            {"type": "sync_start", "room": "room-1"},
            event,
            {"type": "sync_end", "room": "room-1"},
        ])

    def test_shared_undo_redo_and_empty_room_history(self):
        first, second = self.connect(), self.connect()
        self.join(first, "room-1")
        self.join(second, "room-1")
        event = stroke(10)
        self.board.handle(first, event)
        first.events.clear()
        second.events.clear()
        self.board.handle(second, {"type": "undo"})
        self.board.handle(first, {"type": "redo"})
        self.assertEqual(first.events, [{"type": "undo"}, event])
        self.assertEqual(first.events, second.events)

        self.board.leave(first)
        self.board.leave(second)
        late = self.connect()
        self.join(late, "room-1")
        self.assertEqual(late.events[1:-1], [event])

    def test_invalid_join_does_not_enter_a_room(self):
        client = self.connect()
        self.join(client, "missing")
        self.board.handle(client, stroke(10))
        self.assertEqual(client.events, [])
        self.join(client, "room-1")
        self.assertEqual([event["type"] for event in client.events], ["sync_start", "sync_end"])


class MessagesTest(unittest.TestCase):
    def test_largest_stroke_fits_a_frame(self):
        event = {**stroke(0), "points": [[1279, 719]] * MAX_STROKE_POINTS}
        text = encode_message(event)
        self.assertLessEqual(len(text.encode("utf-8")), MAX_MESSAGE)
        self.assertEqual(parse_message(text), event)

    def test_invalid_strokes_are_ignored(self):
        for points in ([[0, 0]], [[1280, 0], [0, 0]], [[True, 0], [0, 0]]):
            with self.subTest(points=points):
                self.assertIsNone(parse_message(encode_message({**stroke(0), "points": points})))
