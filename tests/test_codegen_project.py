import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import (generate_all, generate_java, generate_cpp,
                 generate_pathplanner_json, load_game, PathPlanner,
                 RobotConfig, save_project, load_project)
from app.config import POI


def planned_path(drivetrain="swerve"):
    game = load_game("Crescendo")
    robot = RobotConfig(width=0.7, length=0.9, height=0.8,
                        max_velocity=3.0, max_acceleration=2.0,
                        drivetrain=drivetrain)
    planner = PathPlanner(game, robot)
    path = planner.plan_path((1.0, 1.0), [(4.5, 2.0), (15.1, 4.0)])
    return path, robot


class TestCodegen(unittest.TestCase):
    def test_java_swerve_contains_swerve_controller(self):
        path, robot = planned_path("swerve")
        java = generate_java(path, robot, "Crescendo")
        self.assertIn("TrajectoryGenerator", java)
        self.assertIn("SwerveControllerCommand", java)
        self.assertIn("HolonomicDriveController", java)
        self.assertIn("1.000, 1.000", java)
        # Final waypoint is the Speaker approach point, not the Speaker itself.
        self.assertIn("13.800", java)
        self.assertNotIn("15.100", java)
        self.assertNotIn("RamseteCommand", java)

    def test_java_differential_contains_ramsete(self):
        path, robot = planned_path("differential")
        java = generate_java(path, robot, "Crescendo")
        self.assertIn("TrajectoryGenerator", java)
        self.assertIn("RamseteCommand", java)
        self.assertIn("1.000, 1.000", java)
        self.assertIn("13.800", java)
        self.assertNotIn("SwerveControllerCommand", java)

    def test_cpp_swerve_contains_swerve_controller(self):
        path, robot = planned_path("swerve")
        cpp = generate_cpp(path, robot, "Crescendo")
        self.assertIn("TrajectoryGenerator", cpp)
        self.assertIn("SwerveControllerCommand", cpp)
        self.assertIn("HolonomicDriveController", cpp)
        self.assertIn("13.800_m", cpp)
        self.assertNotIn("RamseteCommand", cpp)

    def test_cpp_differential_contains_ramsete(self):
        path, robot = planned_path("differential")
        cpp = generate_cpp(path, robot, "Crescendo")
        self.assertIn("TrajectoryGenerator", cpp)
        self.assertIn("RamseteCommand", cpp)
        self.assertIn("13.800_m", cpp)
        self.assertNotIn("SwerveControllerCommand", cpp)

    def test_pathplanner_json_is_valid(self):
        path, robot = planned_path()
        text = generate_pathplanner_json(path, robot, "Crescendo")
        data = json.loads(text)
        self.assertEqual(data["version"], 1)
        anchors = [(w["anchorPoint"]["x"], w["anchorPoint"]["y"])
                   for w in data["waypoints"]]
        self.assertAlmostEqual(anchors[0][0], 1.0, places=2)
        self.assertAlmostEqual(anchors[-1][0], 13.8, places=2)
        self.assertAlmostEqual(anchors[-1][1], 4.0, places=2)
        self.assertEqual(data["globalConstraints"]["maxVelocity"], 3.0)

    def test_generate_all_keys(self):
        path, robot = planned_path()
        files = generate_all(path, robot, "Crescendo")
        self.assertEqual(set(files.keys()),
                         {"AutonPath.java", "AutonPath.cpp", "AutonPath.path", "path.json"})


class TestProject(unittest.TestCase):
    def test_save_load_roundtrip(self):
        robot = RobotConfig(width=0.7, length=0.9, height=0.8)
        pois = [POI(4.5, 2.0, "note", "Note 1"), POI(15.1, 4.0, "target", "Speaker")]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "auton.json")
            save_project(path, "Crescendo", robot, (1.0, 1.0), pois,
                         [(1.0, 1.0), (4.5, 2.0), (15.1, 4.0)],
                         cad_info={"source": "robot.stl", "length": 0.8})
            loaded = load_project(path)
            self.assertEqual(loaded["game"], "Crescendo")
            self.assertEqual(loaded["start"], (1.0, 1.0))
            self.assertEqual(len(loaded["pois"]), 2)
            self.assertEqual(loaded["pois"][1].type, "target")
            self.assertAlmostEqual(loaded["robot"].length, 0.9)
            self.assertEqual(loaded["path"][-1], (15.1, 4.0))


if __name__ == "__main__":
    unittest.main()
