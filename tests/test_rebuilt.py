import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import generate_java, list_games, load_game, PathPlanner, RobotConfig


def make_robot():
    return RobotConfig(width=0.7, length=0.9, height=0.8,
                       max_velocity=3.0, max_acceleration=2.0)


class TestRebuiltField(unittest.TestCase):
    def test_field_size(self):
        game = load_game("Rebuilt")
        self.assertEqual((game.field_length, game.field_width), (16.54, 8.07))

    def test_hub_positions_from_manual(self):
        game = load_game("Rebuilt")
        red = game.piece_by_name("Red Hub")
        blue = game.piece_by_name("Blue Hub")
        self.assertAlmostEqual(red.x, 4.03, places=2)
        self.assertAlmostEqual(red.y, 4.03, places=2)
        self.assertAlmostEqual(blue.x, 12.51, places=2)
        self.assertAlmostEqual(blue.y, 4.03, places=2)
        self.assertEqual(red.type, "target")
        self.assertEqual(blue.type, "target")
        self.assertEqual((red.width, red.height), (1.19, 1.19))

    def test_list_games_includes_rebuilt(self):
        self.assertIn("Rebuilt", list_games())

    def test_fuel_grid_is_representative_only(self):
        game = load_game("Rebuilt")
        fuels = [e for e in game.field_elements if e.name.startswith("Fuel")]
        self.assertEqual(len(fuels), 6)
        for f in fuels:
            self.assertEqual((f.width, f.height), (0.15, 0.15))
            self.assertTrue(5.65 <= f.x <= 10.89)
            self.assertTrue(3.12 <= f.y <= 4.95)


class TestRebuiltPlanning(unittest.TestCase):
    def test_plan_through_fuel_to_hub_approach(self):
        game = load_game("Rebuilt")
        hub = game.piece_by_name("Red Hub")
        robot = make_robot()
        planner = PathPlanner(game, robot)
        path = planner.plan_path((1.0, 1.0), [(6.5, 4.03), (4.03, 4.03)])
        self.assertTrue(len(path) > 10)
        # The path passes near the Fuel piece it was told to collect.
        self.assertTrue(
            any(abs(x - 6.5) < 0.5 and abs(y - 4.03) < 0.5 for x, y in path))
        # No point drives through the Hub itself.
        for x, y in path:
            self.assertFalse(
                abs(x - hub.x) < (hub.width + robot.length) / 2
                and abs(y - hub.y) < (hub.height + robot.width) / 2,
                "path point inside Red Hub: %s" % ((x, y),))
        # Final point is the Hub approach point, 0.8 m outside its face.
        self.assertAlmostEqual(path[-1][0], 5.425, places=2)
        self.assertAlmostEqual(path[-1][1], 4.03, places=2)

    def test_codegen_contains_approach_point(self):
        game = load_game("Rebuilt")
        robot = make_robot()
        planner = PathPlanner(game, robot)
        path = planner.plan_path((1.0, 1.0), [(6.5, 4.03), (4.03, 4.03)])
        java = generate_java(path, robot, "Rebuilt")
        self.assertIn("SwerveControllerCommand", java)
        self.assertIn("5.425", java)


if __name__ == "__main__":
    unittest.main()
