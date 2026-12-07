"""Small geometry and export helpers, carried over from the original."""
import csv
import json
import math
import os


class Utils:
    @staticmethod
    def distance(p1, p2):
        return math.hypot(p2[0] - p1[0], p2[1] - p1[1])

    @staticmethod
    def midpoint(p1, p2):
        return ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)

    @staticmethod
    def angle_between(p1, p2):
        return math.atan2(p2[1] - p1[1], p2[0] - p1[0])

    @staticmethod
    def rotate_point(point, angle, origin=(0, 0)):
        ox, oy = origin
        px, py = point
        qx = ox + math.cos(angle) * (px - ox) - math.sin(angle) * (py - oy)
        qy = oy + math.sin(angle) * (px - ox) + math.cos(angle) * (py - oy)
        return qx, qy

    @staticmethod
    def format_path(path):
        return [{"x": round(x, 3), "y": round(y, 3)} for x, y in path]

    @staticmethod
    def point_in_rect(point, rect_center, width, height):
        x, y = point
        cx, cy = rect_center
        return (cx - width / 2 <= x <= cx + width / 2
                and cy - height / 2 <= y <= cy + height / 2)

    @staticmethod
    def path_length(path):
        total = 0.0
        for a, b in zip(path, path[1:]):
            total += math.hypot(b[0] - a[0], b[1] - a[1])
        return total

    @staticmethod
    def headings(path):
        """Heading in radians for each point, from the next point."""
        out = []
        for i, p in enumerate(path):
            if i + 1 < len(path):
                out.append(math.atan2(path[i + 1][1] - p[1], path[i + 1][0] - p[0]))
            elif i > 0:
                out.append(math.atan2(p[1] - path[i - 1][1], p[0] - path[i - 1][0]))
            else:
                out.append(0.0)
        return out

    @staticmethod
    def write_path_to_json(path, filename="path.json"):
        data = [{"x": round(x, 3), "y": round(y, 3)} for x, y in path]
        with open(filename, "w") as f:
            json.dump(data, f, indent=2)

    @staticmethod
    def write_path_to_csv(path, filename="path.csv"):
        with open(filename, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["x", "y"])
            for x, y in path:
                writer.writerow([round(x, 3), round(y, 3)])

    @staticmethod
    def load_data_file(name):
        base = os.path.join(os.path.dirname(__file__), "..", "data", name)
        with open(base) as f:
            return json.load(f)
