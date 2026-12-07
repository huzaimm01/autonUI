import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import load_game, RobotConfig, PathPlanner


def make_robot():
    return RobotConfig(width=0.7, length=0.9, height=0.8,
                       max_velocity=3.0, max_acceleration=2.0)


class TestPlanner(unittest.TestCase):
    def test_start_to_goal_avoids_obstacle(self):
        game = load_game("Reefscape")
        planner = PathPlanner(game, make_robot())
        # Crate obstacle is at (2.0, 3.5), size 1.0 by 1.0.
        # A straight line from (1.0, 3.5) to (4.0, 3.5) runs through it.
        path = planner.plan_path((1.0, 3.5), [(4.0, 3.5)])
        self.assertTrue(len(path) > 2)
        for x, y in path:
            inflated = abs(x - 2.0) < (1.0 + 0.9) / 2 and abs(y - 3.5) < (1.0 + 0.7) / 2
            self.assertFalse(inflated, "path point inside inflated crate: %s" % ((x, y),))
        self.assertAlmostEqual(path[0][0], 1.0, places=2)
        self.assertAlmostEqual(path[-1][0], 4.0, places=2)

    def test_multi_goal_order(self):
        game = load_game("Crescendo")
        planner = PathPlanner(game, make_robot())
        goals = [(4.5, 2.0), (8.9, 2.0), (12.2, 4.0)]
        path = planner.plan_path((1.0, 1.0), goals)
        self.assertTrue(len(path) > 10)
        # The path passes within one grid cell of each goal, in order.
        seen = []
        for gx, gy in goals:
            idx = min(range(len(path)),
                      key=lambda i: (path[i][0] - gx) ** 2 + (path[i][1] - gy) ** 2)
            dist = ((path[idx][0] - gx) ** 2 + (path[idx][1] - gy) ** 2) ** 0.5
            self.assertLess(dist, 0.3, "goal not reached: %s" % ((gx, gy),))
            seen.append(idx)
        self.assertEqual(seen, sorted(seen), "goals visited out of order")
        self.assertAlmostEqual(path[-1][0], 12.2, places=2)
        self.assertAlmostEqual(path[-1][1], 4.0, places=2)

    def test_smoothing_keeps_endpoints(self):
        game = load_game("Crescendo")
        planner = PathPlanner(game, make_robot())
        raw = planner.a_star((1.0, 1.0), (6.0, 4.0))
        self.assertTrue(len(raw) > 3)
        smooth = planner.smooth_path(raw)
        self.assertEqual(smooth[0], raw[0])
        self.assertEqual(smooth[-1], raw[-1])

    def test_time_estimate_sane(self):
        game = load_game("Crescendo")
        planner = PathPlanner(game, make_robot())
        path = planner.plan_path((1.0, 1.0), [(15.1, 4.0)])
        length = planner.path_length(path)
        seconds = planner.estimate_time(path)
        self.assertGreater(length, 10.0)
        self.assertGreater(seconds, length / 3.0)
        self.assertLess(seconds, 20.0)

    def test_no_path_when_goal_outside_field(self):
        game = load_game("Crescendo")
        planner = PathPlanner(game, make_robot())
        self.assertEqual(planner.plan_path((1.0, 1.0), [(99.0, 99.0)]), [])


if __name__ == "__main__":
    unittest.main()
