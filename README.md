autonUI

Pick a season, upload a CAD model of your robot, click the field to set a starting position and pin points of interest, and let autonUI plan the path, visualize it on the field, and export code you can drop directly into a robot project.

What it does

* Built-in fields: Includes Crescendo 2024 (16.45 m × 8.02 m), Reefscape 2025 (16.30 m × 8.10 m), and Rebuilt 2026 (16.54 m × 8.07 m), using field data from this repository.
* CAD upload: Supports STL and OBJ files. Reads the bounding box to automatically populate robot length, width, and height, then generates a top-down 2D robot sprite for field visualization. STEP support is available when trimesh is installed.
* Path planning: Uses A* on a 0.2 m grid, accounting for the robot footprint, obstacles, and target structures. Paths are smoothed, with travel times estimated from maximum velocity and acceleration. POIs are visited in the order specified. When navigating to a target, the robot stops 0.8 m before reaching it rather than driving through it.
* POI pinning: Select an actual field element from the list to pin it at its exact location, or click anywhere on the field. Clicks within 0.5 m of a field element automatically snap to it. POIs can also be reordered or deleted.
* Path playback: Animates the robot sprite along the planned path at its estimated speed. The sprite is scaled to the robot’s actual length and width, using either CAD dimensions or manually entered robot dimensions.
* Code export: Generates WPILib Java and C++ code based on the drivetrain selected in the app. Swerve drivetrains use SwerveControllerCommand with a HolonomicDriveController, while differential drivetrains use RamseteCommand. Also exports a PathPlanner path JSON file, along with path.json and path.csv. All generated files contain the actual planned waypoints.
* Project management: Save and load autonomous projects as JSON files, including the selected game, robot configuration, starting position, POIs, planned path, and CAD information.

# How to run

Desktop app:

```
pip install -r requirements.txt
python3 run_gui.py
```

Web app:
```
python3 run_web.py

```
Run tests

```
python3 -m unittest discover -s tests -v
```
Test results

All 32 tests pass on this machine. Coverage includes obstacle avoidance, ordered POI navigation, endpoint preservation during path smoothing, CAD bounding boxes and sprite generation, swerve and differential code generation, field-element pinning, and target structures blocking the path. The suite also includes a full end-to-end Crescendo run.

Two smoke tests produced the following results:

* Crescendo: 65 waypoints, 13.38 m total distance, and an estimated 6.0 s. The route starts at (1.0, 1.0), passes through a Note at (4.5, 2.0), and ends at the Speaker approach point at (13.8, 4.0).
* Rebuilt: 48 waypoints, 9.62 m total distance, and an estimated 4.7 s. The route starts at (1.0, 1.0), passes through Fuel 1 at (6.5, 4.03), and ends at the Red Hub approach point at (5.425, 4.03).

Known limitations

* Field element accuracy: Hub positions are taken from the official FIRST manual. Bump, Trench, Depot, Tower, and Outpost positions are estimated from the top-down field image and must be verified against official field drawings before competition use. Only six Fuel pieces are represented, rather than all 504 Fuel balls.
* Generated control gains: The gains in the generated Java and C++ files are example values and must be tuned for the actual robot before running the code.
* Travel time estimates: Uses a trapezoidal motion profile rather than a full physics simulation. Turning, wheel slip, and intake time are not modelled.
* CAD units: CAD dimensions are assumed to be in metres. Files with a largest dimension greater than 10 are assumed to use millimetres and automatically converted to metres. Other units require manual correction in the robot dimensions fields.
* Version history: The previous version is preserved in Git history.
