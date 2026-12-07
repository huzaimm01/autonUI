"""End-to-end smoke test: planner plus CAD plus code generation on Crescendo.

Run headless: python3 -m unittest tests.test_smoke -v
Writes generated files to a temp dir and checks they are non-empty.
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import (generate_all, load_cad, load_game, make_sprite,
                 PathPlanner, RobotConfig, save_project, write_sample_stl)
from app.config import POI


class TestSmoke(unittest.TestCase):
    def test_crescendo_end_to_end(self):
        game = load_game("Crescendo")
        self.assertEqual((game.field_length, game.field_width), (16.45, 8.02))
        with tempfile.TemporaryDirectory() as tmp:
            stl_path = os.path.join(tmp, "robot.stl")
            write_sample_stl(stl_path, length=0.8, width=0.6, height=0.5)
            cad = load_cad(stl_path)
            robot = RobotConfig(width=cad["width"], length=cad["length"],
                                height=cad["height"], max_velocity=3.0,
                                max_acceleration=2.0)
            sprite = os.path.join(tmp, "sprite.png")
            make_sprite(cad, sprite)
            self.assertTrue(os.path.getsize(sprite) > 100)

            start = (1.0, 1.0)
            pois = [POI(4.5, 2.0, "note", "Note 1"),
                    POI(15.1, 4.0, "target", "Speaker")]
            planner = PathPlanner(game, robot)
            path = planner.plan_path(start, [(p.x, p.y) for p in pois])
            self.assertTrue(len(path) > 10)
            self.assertAlmostEqual(path[0][0], 1.0, places=2)
            # Final point is the Speaker approach point, 0.8 m outside
            # its face toward the field centre, not the Speaker itself.
            self.assertAlmostEqual(path[-1][0], 13.8, places=2)
            self.assertAlmostEqual(path[-1][1], 4.0, places=2)
            length = planner.path_length(path)
            seconds = planner.estimate_time(path)
            self.assertGreater(length, 10.0)
            self.assertGreater(seconds, 0.0)
            self.assertLess(seconds, 20.0)

            files = generate_all(path, robot, "Crescendo")
            # This robot is swerve, so the Java export must be swerve code.
            self.assertIn("SwerveControllerCommand", files["AutonPath.java"])
            self.assertNotIn("RamseteCommand", files["AutonPath.java"])
            for name, text in files.items():
                out = os.path.join(tmp, name)
                with open(out, "w") as f:
                    f.write(text)
                self.assertGreater(os.path.getsize(out), 100, name)
            pp = json.loads(files["AutonPath.path"])
            self.assertEqual(pp["waypoints"][0]["anchorPoint"]["x"], 1.0)

            proj = os.path.join(tmp, "auton.json")
            save_project(proj, "Crescendo", robot, start, pois, path,
                         cad_info={"source": "robot.stl", "length": 0.8})
            self.assertTrue(os.path.getsize(proj) > 100)
            print("smoke: path %d points, %.2f m, %.2f s"
                  % (len(path), length, seconds))


if __name__ == "__main__":
    unittest.main()
