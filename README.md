# autonUI

I built this to plan FRC auton paths without hand-writing waypoints. Pick a
game, upload a CAD of the robot, click the field to set a start and pin
points of interest, and it plans the path, shows it on the field, and
exports code I can drop into a robot project.

## What it does

- Built-in fields for Crescendo 2024 (16.45 m by 8.02 m) and Reefscape 2025
  (16.30 m by 8.10 m), from the field data in this repo.
- CAD upload for STL and OBJ. It reads the bounding box, fills in robot
  length, width, and height, and draws a top-down 2D sprite of the robot
  on the field. STEP works only if trimesh is installed.
- A* planning on a 0.2 m grid, with the robot footprint checked against
  obstacles, smoothing, and a time estimate from max velocity and
  acceleration. It plans through POIs in the order I list them.
- POI pinning: click to set the start, click to add notes, targets, or
  waypoints, reorder them, or delete them.
- Playback: the robot sprite moves along the planned path at the
  estimated speed.
- Code export: WPILib Java and C++ using TrajectoryGenerator and
  RamseteCommand, a PathPlanner path JSON, and path.json and path.csv.
  The generated files contain the actual planned waypoints.
- Save and load auton projects as JSON, with the game, robot, start,
  POIs, path, and CAD info.

## How I run it

Desktop app:

```
pip install -r requirements.txt
python3 run_gui.py
```

Web app:

```
python3 run_web.py
```

Tests:

```
python3 -m unittest discover -s tests -v
```

15 tests, all passing on this machine. They cover the planner going
around an obstacle, POIs visited in order, smoothing keeping the
endpoints, CAD bounding boxes and sprites, code generation containing
the waypoints, and a full Crescendo run end to end. One smoke run gave
71 points, 14.63 m, about 6.4 s, from (1.0, 1.0) through a note at
(4.5, 2.0) to the Speaker at (15.1, 4.0).

## Limits I know about

- Only Crescendo 2024 and Reefscape 2025 are built in. I left out
  REBUILT 2026. Its field size is in the official FIRST manual
  (about 8.07 m by 16.54 m) but I did not verify element positions well
  enough to ship them, so I did not guess.
- The Java and C++ exports use RamseteCommand, which is for
  differential drive. For a swerve robot, use the PathPlanner JSON
  export in PathPlanner instead.
- The time estimate is a trapezoidal estimate, not a full simulation.
  It does not model turning, wheel slip, or intake time.
- CAD units are assumed to be metres. Files clearly in millimetres
  (largest dimension over 10) are divided by 1000. Other units need
  manual correction in the robot size fields.
- The previous version is preserved in git history.
