"""Web version of autonUI, same core planner as the desktop app.

Crescendo 2024, Reefscape 2025, and Rebuilt 2026. POST /plan with a start and a
list of POIs, in visit order. Returns the planned path, its length in
metres, and the time estimate in seconds.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from flask import Flask, jsonify, render_template, request

from app import PathPlanner, RobotConfig, generate_all, list_games, load_game

app = Flask(__name__)
games = {name: load_game(name) for name in list_games()}


@app.route("/")
def index():
    return render_template("index.html", games=list_games())


@app.route("/games")
def get_games():
    out = {}
    for name, game in games.items():
        out[name] = {
            "field_width": game.field_width,
            "field_length": game.field_length,
            "elements": [e.to_dict() for e in game.field_elements],
        }
    return jsonify(out)


@app.route("/plan", methods=["POST"])
def plan():
    data = request.get_json(force=True)
    try:
        game = games[data["game"]]
        robot = RobotConfig(
            width=float(data["robot_width"]),
            length=float(data["robot_length"]),
            height=float(data.get("robot_height", 0.8)),
            max_velocity=float(data.get("max_velocity", 3.0)),
            max_acceleration=float(data.get("max_acceleration", 2.0)),
            drivetrain=data.get("drivetrain", "swerve"),
        )
        start = (float(data["start"][0]), float(data["start"][1]))
        pois = data.get("pois") or data.get("goals") or []
        goals = [(float(p[0]), float(p[1])) if isinstance(p, (list, tuple))
                 else (float(p["x"]), float(p["y"])) for p in pois]
        if not goals:
            return jsonify({"error": "Add at least one POI"}), 400
        planner = PathPlanner(game, robot)
        path = planner.plan_path(start, goals)
        if not path:
            return jsonify({"error": "No valid path found"}), 400
        return jsonify({
            "path": [{"x": round(x, 3), "y": round(y, 3)} for x, y in path],
            "length_m": round(planner.path_length(path), 2),
            "time_s": round(planner.estimate_time(path), 2),
        })
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/codegen", methods=["POST"])
def codegen():
    data = request.get_json(force=True)
    try:
        game = games[data["game"]]
        robot = RobotConfig(
            width=float(data["robot_width"]),
            length=float(data["robot_length"]),
            height=float(data.get("robot_height", 0.8)),
            max_velocity=float(data.get("max_velocity", 3.0)),
            max_acceleration=float(data.get("max_acceleration", 2.0)),
            drivetrain=data.get("drivetrain", "swerve"),
        )
        start = (float(data["start"][0]), float(data["start"][1]))
        pois = data.get("pois") or data.get("goals") or []
        goals = [(float(p[0]), float(p[1])) if isinstance(p, (list, tuple))
                 else (float(p["x"]), float(p["y"])) for p in pois]
        planner = PathPlanner(game, robot)
        path = planner.plan_path(start, goals)
        if not path:
            return jsonify({"error": "No valid path found"}), 400
        return jsonify(generate_all(path, robot, game.name))
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


if __name__ == "__main__":
    app.run(debug=True)
