import unittest

from history import RoomHistory


class RoomHistoryTest(unittest.TestCase):
    def test_undo_and_redo_preserve_order(self):
        history = RoomHistory()
        history.add("first")
        history.add("second")

        self.assertTrue(history.undo())
        self.assertTrue(history.undo())
        self.assertEqual(history.strokes, ())
        self.assertFalse(history.undo())
        self.assertEqual(history.redo(), "first")
        self.assertEqual(history.redo(), "second")
        self.assertEqual(history.strokes, ("first", "second"))
        self.assertIsNone(history.redo())

    def test_new_stroke_discards_redo(self):
        history = RoomHistory()
        history.add("old")
        history.undo()
        history.add("new")

        self.assertIsNone(history.redo())
        self.assertEqual(history.strokes, ("new",))
