"""Save and load auton projects as JSON."""
import json

from .config import POI, RobotConfig

VERSION = 1


def save_project(path, game_name, robot, start, pois, planned_path, cad_info=None):
    data = {
        "version": VERSION,
        "game": game_name,
        "robot": robot.to_dict(),
        "start": {"x": start[0], "y": start[1]},
        "pois": [p.to_dict() for p in pois],
        "path": [{"x": round(x, 3), "y": round(y, 3)} for x, y in planned_path],
        "cad": cad_info or {},
    }
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    return data


def load_project(path):
    with open(path, "r") as f:
        data = json.load(f)
    robot = RobotConfig.from_dict(data["robot"])
    start = (data["start"]["x"], data["start"]["y"])
    pois = [POI.from_dict(d) for d in data.get("pois", [])]
    planned = [(p["x"], p["y"]) for p in data.get("path", [])]
    return {
        "version": data.get("version", 1),
        "game": data["game"],
        "robot": robot,
        "start": start,
        "pois": pois,
        "path": planned,
        "cad": data.get("cad", {}),
    }
