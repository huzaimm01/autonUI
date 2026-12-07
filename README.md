# autonUI

I built this to plan FRC auton paths without hand-writing waypoints. Pick a
game, upload a CAD of the robot, click the field to set a start and pin
points of interest, and it plans the path, shows it on the field, and
exports code I can drop into a robot project.

## What it does

- Built-in fields for Crescendo 2024 (16.45 m by 8.02 m), Reefscape 2025
  (16.30 m by 8.10 m), and Rebuilt 2026 (16.54 m by 8.07 m), from the
  field data in this repo.
- CAD upload for STL and OBJ. It reads the bounding box, fills in robot
  length, width, and height, and draws a top-down 2D sprite of the robot
  on the field. STEP works only if trimesh is installed.
- A* planning on a 0.2 m grid, with the robot footprint checked against
  obstacles and target structures, smoothing, and a time estimate from
  max velocity and acceleration. It plans through POIs in the order I
  list them. A path to a target stops 0.8 m in front of it instead of
  driving through it.
- POI pinning: pick a real field piece from the list to pin it at its
  exact spot, or click the field. Clicking within 0.5 m of a piece
  snaps the POI to that piece. Reorder POIs or delete them.
- Playback: the robot sprite moves along the planned path at the
  estimated speed. The sprite is sized from the real robot length
  and width, from the CAD or the robot fields.
- Code export: WPILib Java and C++ that match the drivetrain picked
  in the app. Swerve robots get SwerveControllerCommand with a
  HolonomicDriveController. Differential robots get RamseteCommand.
  There is also a PathPlanner path JSON, and path.json and path.csv.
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

32 tests, all passing on this machine. They cover the planner going
around an obstacle, POIs visited in order, smoothing keeping the
endpoints, CAD bounding boxes and sprites, swerve and differential
code generation, pinning real field pieces, and target structures
blocking the path, plus a full Crescendo run end to end. One smoke
run gave 65 points, 13.38 m, about 6.0 s, from (1.0, 1.0) through a
note at (4.5, 2.0) to the Speaker approach point at (13.8, 4.0).
A Rebuilt smoke run gave 48 points, 9.62 m, about 4.7 s, from
(1.0, 1.0) through Fuel 1 at (6.5, 4.03) to the Red Hub approach
point at (5.425, 4.03).

## Limits I know about

- Rebuilt 2026 is built in, but only the field size and the Hub
  positions are from the official FIRST manual. Bump, Trench,
  Depot, Tower, and Outpost positions are estimated from the
  top-down field photo and must be verified against official
  field drawings before competition use. Only 6 Fuel pieces are
  listed, representative of the 504 Fuel balls, not all of them.
- The gains in the generated Java and C++ files are example values.
  Tune them for the real robot before running the code.
- The time estimate is a trapezoidal estimate, not a full simulation.
  It does not model turning, wheel slip, or intake time.
- CAD units are assumed to be metres. Files clearly in millimetres
  (largest dimension over 10) are divided by 1000. Other units need
  manual correction in the robot size fields.
- The previous version is preserved in git history.
