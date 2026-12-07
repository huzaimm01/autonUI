import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import load_game, PathPlanner, RobotConfig


def make_robot():
    return RobotConfig(width=0.7, length=0.9, height=0.8,
                       max_velocity=3.0, max_acceleration=2.0)


def rect_distance(x, y, element):
    """Distance from a point to an element rectangle, 0 if inside it."""
    dx = max(element.x - element.width / 2 - x, 0.0,
             x - (element.x + element.width / 2))
    dy = max(element.y - element.height / 2 - y, 0.0,
             y - (element.y + element.height / 2))
    return math.hypot(dx, dy)


def point_in_inflated_rect(x, y, element, robot):
    return (abs(x - element.x) < (element.width + robot.length) / 2
            and abs(y - element.y) < (element.height + robot.width) / 2)


class TestPoiPinning(unittest.TestCase):
    def test_pin_note_2_gives_exact_coords(self):
        game = load_game("Crescendo")
        poi = game.poi_for_piece("Note 2")
        self.assertEqual((poi.x, poi.y), (5.6, 4.0))
        self.assertEqual(poi.type, "note")
        self.assertEqual(poi.name, "Note 2")

    def test_pinnable_pieces(self):
        crescendo = load_game("Crescendo")
        pieces = crescendo.pinnable_pieces()
        self.assertEqual(len(pieces), 11)
        self.assertEqual([p.name for p in pieces if p.type == "note"],
                         ["Note %d" % i for i in range(1, 10)])
        self.assertEqual(sorted(p.name for p in pieces if p.type == "target"),
                         ["Amp", "Speaker"])
        reefscape = load_game("Reefscape")
        reef_pieces = reefscape.pinnable_pieces()
        self.assertEqual(len(reef_pieces), 7)
        self.assertEqual(sorted(p.name for p in reef_pieces if p.type == "target"),
                         ["Reef"])
        # The Crate is an obstacle, not a piece to pin.
        self.assertNotIn("Crate", [p.name for p in reef_pieces])

    def test_snap_near_note(self):
        game = load_game("Crescendo")
        snapped = game.snap_to_piece(5.7, 4.1)
        self.assertIsNotNone(snapped)
        self.assertEqual(snapped.name, "Note 2")
        self.assertEqual((snapped.x, snapped.y), (5.6, 4.0))

    def test_snap_misses_far_click(self):
        game = load_game("Crescendo")
        self.assertIsNone(game.snap_to_piece(1.0, 1.0))
        self.assertIsNone(game.snap_to_piece(5.7, 5.0))

    def test_unknown_piece_raises(self):
        game = load_game("Crescendo")
        with self.assertRaises(ValueError):
            game.poi_for_piece("Note 99")


class TestBlockingTargets(unittest.TestCase):
    def test_speaker_blocks_path(self):
        game = load_game("Crescendo")
        speaker = game.piece_by_name("Speaker")
        robot = make_robot()
        planner = PathPlanner(game, robot)
        path = planner.plan_path((1.0, 1.0), [(15.1, 4.0)])
        self.assertTrue(len(path) > 10)
        for x, y in path:
            self.assertFalse(point_in_inflated_rect(x, y, speaker, robot),
                             "path point inside Speaker: %s" % ((x, y),))
        # Final point is the approach point, 0.8 m outside the face.
        self.assertAlmostEqual(path[-1][0], 13.8, places=2)
        self.assertAlmostEqual(path[-1][1], 4.0, places=2)
        self.assertLessEqual(rect_distance(path[-1][0], path[-1][1], speaker), 1.0)

    def test_amp_blocks_path(self):
        game = load_game("Crescendo")
        amp = game.piece_by_name("Amp")
        robot = make_robot()
        planner = PathPlanner(game, robot)
        path = planner.plan_path((4.0, 4.0), [(1.2, 4.0)])
        self.assertTrue(len(path) > 2)
        for x, y in path:
            self.assertFalse(point_in_inflated_rect(x, y, amp, robot),
                             "path point inside Amp: %s" % ((x, y),))
        self.assertAlmostEqual(path[-1][0], 2.5, places=2)
        self.assertLessEqual(rect_distance(path[-1][0], path[-1][1], amp), 1.0)

    def test_reef_blocks_path(self):
        game = load_game("Reefscape")
        reef = game.piece_by_name("Reef")
        robot = make_robot()
        planner = PathPlanner(game, robot)
        path = planner.plan_path((1.0, 1.0), [(14.0, 4.5)])
        self.assertTrue(len(path) > 10)
        for x, y in path:
            self.assertFalse(point_in_inflated_rect(x, y, reef, robot),
                             "path point inside Reef: %s" % ((x, y),))
        self.assertLessEqual(rect_distance(path[-1][0], path[-1][1], reef), 1.0)

    def test_note_goal_is_not_offset(self):
        game = load_game("Crescendo")
        robot = make_robot()
        planner = PathPlanner(game, robot)
        path = planner.plan_path((1.0, 1.0), [(5.6, 4.0)])
        self.assertTrue(len(path) > 2)
        self.assertAlmostEqual(path[-1][0], 5.6, places=2)
        self.assertAlmostEqual(path[-1][1], 4.0, places=2)


if __name__ == "__main__":
    unittest.main()
