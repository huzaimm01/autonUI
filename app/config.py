"""Game, field element, robot, and POI config for autonUI.

Coordinate system, fixed from the original:
X is the long field axis, 0 to field_length.
Y is the short axis, 0 to field_width.
His data files use that layout. Crescendo is 16.45 m long by 8.02 m wide,
Reefscape is 16.30 m long by 8.10 m wide, Rebuilt is 16.54 m long by
8.07 m wide. A field element's width runs
along X and its height runs along Y.
"""
import json
import math
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
GAMES = ("Crescendo", "Reefscape", "Rebuilt")


class FieldElement:
    def __init__(self, name, x, y, width=1.0, height=1.0, type="obstacle"):
        self.name = name
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.type = type

    @staticmethod
    def from_dict(d):
        return FieldElement(
            name=d["name"],
            x=d["x"],
            y=d["y"],
            width=d.get("width", 1.0),
            height=d.get("height", 1.0),
            type=d.get("type", "obstacle"),
        )

    def to_dict(self):
        return {
            "name": self.name,
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "type": self.type,
        }


class GameConfig:
    def __init__(self, name, field_width, field_length, point_values, field_elements):
        self.name = name
        self.field_width = field_width
        self.field_length = field_length
        self.point_values = point_values
        self.field_elements = field_elements

    @staticmethod
    def from_file(path):
        with open(path, "r") as f:
            data = json.load(f)
        elements = [FieldElement.from_dict(e) for e in data.get("field_elements", [])]
        return GameConfig(
            name=data["name"],
            field_width=data["field_width"],
            field_length=data["field_length"],
            point_values=data.get("point_values", {}),
            field_elements=elements,
        )

    def obstacles(self):
        return [e for e in self.field_elements if e.type == "obstacle"]

    def notes(self):
        return [e for e in self.field_elements if e.type == "note"]

    def targets(self):
        return [e for e in self.field_elements if e.type == "target"]

    def blocking_elements(self):
        """Elements the robot must not drive through, with the robot
        footprint inflated. Obstacles plus target structures such as
        the Speaker, Amp, and Reef. Notes are pieces to collect, not
        structures, so they do not block."""
        return [e for e in self.field_elements
                if e.type in ("obstacle", "target")]

    def target_at(self, x, y, tol=0.5):
        """The target structure nearest (x, y), if within tol metres."""
        best = None
        best_d = None
        for e in self.targets():
            d = math.hypot(x - e.x, y - e.y)
            if d <= tol and (best_d is None or d < best_d):
                best = e
                best_d = d
        return best

    def approach_point_for(self, element, offset=0.8):
        """Point offset metres outside the face of a target structure,
        toward the field centre. The robot stops there instead of
        driving into the structure."""
        cx = self.field_length / 2.0
        cy = self.field_width / 2.0
        dx = cx - element.x
        dy = cy - element.y
        dist = math.hypot(dx, dy)
        if dist == 0:
            ux, uy = -1.0, 0.0
        else:
            ux, uy = dx / dist, dy / dist
        # Distance from the centre to the face along this direction.
        t = float("inf")
        if ux != 0:
            t = min(t, abs(element.width / 2.0 / ux))
        if uy != 0:
            t = min(t, abs(element.height / 2.0 / uy))
        if t == float("inf"):
            t = element.width / 2.0
        ax = element.x + ux * (t + offset)
        ay = element.y + uy * (t + offset)
        ax = min(max(ax, 0.0), self.field_length)
        ay = min(max(ay, 0.0), self.field_width)
        return (ax, ay)

    def pinnable_pieces(self):
        """The real field pieces a POI can pin: notes to collect plus
        scoring targets. Obstacles such as the Reefscape Crate are not
        pinnable."""
        return [e for e in self.field_elements
                if e.type in ("note", "target")]

    def piece_by_name(self, name):
        for e in self.pinnable_pieces():
            if e.name == name:
                return e
        return None

    def poi_for_piece(self, name):
        """A POI at the exact coordinates of a named field piece."""
        e = self.piece_by_name(name)
        if e is None:
            raise ValueError("No field piece named %s in %s" % (name, self.name))
        return POI(e.x, e.y, e.type, e.name)

    def snap_to_piece(self, x, y, radius=0.5):
        """The nearest pinnable piece within radius metres, or None."""
        best = None
        best_d = None
        for e in self.pinnable_pieces():
            d = math.hypot(x - e.x, y - e.y)
            if d <= radius and (best_d is None or d < best_d):
                best = e
                best_d = d
        return best


def list_games():
    return list(GAMES)


def load_game(name):
    if name not in GAMES:
        raise ValueError("Unknown game: %s. Games are: %s" % (name, ", ".join(GAMES)))
    filename = name.lower() + ".json"
    return GameConfig.from_file(os.path.join(DATA_DIR, filename))


class RobotConfig:
    def __init__(self, width, length, height, max_velocity=3.0,
                 max_acceleration=2.0, drivetrain="swerve"):
        self.width = width
        self.length = length
        self.height = height
        self.max_velocity = max_velocity
        self.max_acceleration = max_acceleration
        self.drivetrain = drivetrain

    def to_dict(self):
        return {
            "width": self.width,
            "length": self.length,
            "height": self.height,
            "max_velocity": self.max_velocity,
            "max_acceleration": self.max_acceleration,
            "drivetrain": self.drivetrain,
        }

    @staticmethod
    def from_dict(d):
        return RobotConfig(
            width=d["width"],
            length=d["length"],
            height=d["height"],
            max_velocity=d.get("max_velocity", 3.0),
            max_acceleration=d.get("max_acceleration", 2.0),
            drivetrain=d.get("drivetrain", "swerve"),
        )


class POI:
    """A point of interest on the field, visited in list order.

    poi_type is "note" for a game piece to collect, "target" for a
    scoring location, or "waypoint" for a plain pass-through point.
    """
    TYPES = ("note", "target", "waypoint")

    def __init__(self, x, y, poi_type="note", name=""):
        if poi_type not in self.TYPES:
            raise ValueError("POI type must be one of: %s" % ", ".join(self.TYPES))
        self.x = float(x)
        self.y = float(y)
        self.type = poi_type
        self.name = name or ("%s %d" % (poi_type, 0))

    def to_dict(self):
        return {"x": self.x, "y": self.y, "type": self.type, "name": self.name}

    @staticmethod
    def from_dict(d):
        return POI(x=d["x"], y=d["y"], poi_type=d.get("type", "note"),
                   name=d.get("name", ""))
