"""CAD upload: STL and OBJ parsing, STEP when a parser is available.

No heavy native dependency is required. STL (binary and ASCII) and OBJ
are parsed with the standard library plus numpy. STEP is tried through
trimesh if it is installed; if it is not, load_cad raises a plain error
that says so, and the app reports it instead of pretending STEP worked.

Units: metres are assumed. If the largest bounding box dimension is
over 10, the file is almost certainly in millimetres, so it is divided
by 1000. The sprite is a top-down 2D projection of the CAD onto the XY
plane. It is a picture only, not a 3D model.
"""
import math
import os
import struct

import numpy as np
from PIL import Image, ImageDraw


class CadError(ValueError):
    pass


def _bbox_from_points(points):
    pts = np.asarray(points, dtype=float)
    if pts.size == 0:
        raise CadError("CAD file has no vertices")
    lo = pts.min(axis=0)
    hi = pts.max(axis=0)
    return lo, hi


def _apply_unit_scale(lo, hi):
    size = hi - lo
    largest = float(size.max())
    if largest > 10.0:
        # Millimetres, not metres. A robot over 10 m long is not real.
        return lo / 1000.0, hi / 1000.0, 0.001
    return lo, hi, 1.0


def _parse_stl(path):
    with open(path, "rb") as f:
        raw = f.read()
    points = []
    if raw[:5].lower() == b"solid" and b"facet" in raw[:5000].lower():
        text = raw.decode("utf-8", errors="ignore")
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("vertex "):
                parts = line.split()
                points.append([float(parts[1]), float(parts[2]), float(parts[3])])
    else:
        if len(raw) < 84:
            raise CadError("STL file is too short to read")
        count = struct.unpack("<I", raw[80:84])[0]
        expected = 84 + count * 50
        if len(raw) < expected:
            raise CadError("STL file is truncated")
        for i in range(count):
            base = 84 + i * 50
            # 12 floats: normal (3) then 3 vertices (9), then 2 attribute bytes.
            vals = struct.unpack("<12f", raw[base:base + 48])
            for v in range(3):
                points.append([vals[3 + v * 3], vals[4 + v * 3], vals[5 + v * 3]])
    if not points:
        raise CadError("No vertices found in STL file")
    return points


def _parse_obj(path):
    points = []
    with open(path, "r", errors="ignore") as f:
        for line in f:
            if line.startswith("v "):
                parts = line.split()
                if len(parts) >= 4:
                    points.append([float(parts[1]), float(parts[2]), float(parts[3])])
    if not points:
        raise CadError("No vertices found in OBJ file")
    return points


def _parse_with_trimesh(path):
    import trimesh
    mesh = trimesh.load(path, force="mesh")
    if hasattr(mesh, "vertices"):
        return np.asarray(mesh.vertices, dtype=float).tolist()
    raise CadError("trimesh could not load this file as a mesh")


def load_cad(path):
    """Return a dict with points, bbox, size, and source format.

    Size is (length, width, height) in metres: X length, Y width, Z height.
    """
    if not os.path.exists(path):
        raise CadError("CAD file not found: %s" % path)
    ext = os.path.splitext(path)[1].lower()
    if ext == ".stl":
        points = _parse_stl(path)
    elif ext == ".obj":
        points = _parse_obj(path)
    elif ext in (".step", ".stp"):
        try:
            points = _parse_with_trimesh(path)
        except ImportError:
            raise CadError(
                "STEP needs trimesh installed (pip install trimesh). "
                "STL and OBJ work without it.")
        except Exception as exc:
            raise CadError("Could not read STEP file: %s" % exc)
    else:
        raise CadError("Unsupported CAD format: %s. Use STL, OBJ, or STEP." % ext)
    lo, hi = _bbox_from_points(points)
    lo, hi, scale = _apply_unit_scale(lo, hi)
    size = hi - lo
    return {
        "points": points,
        "min": [float(v) for v in lo],
        "max": [float(v) for v in hi],
        "length": float(size[0]),
        "width": float(size[1]),
        "height": float(size[2]),
        "unit_scale": scale,
        "format": ext.lstrip("."),
        "source": os.path.basename(path),
    }


def convex_hull_2d(points):
    """Monotone chain convex hull of (x, y) points."""
    pts = sorted(set((round(float(x), 6), round(float(y), 6)) for x, y in points))
    if len(pts) <= 1:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def make_sprite(cad, out_path, size_px=256):
    """Draw a top-down 2D sprite PNG from the CAD XY projection.

    The sprite is drawn to the robot footprint aspect: its pixel width
    maps to length (X) and its pixel height maps to width (Y). The
    image has a transparent background.
    """
    points = [(p[0], p[1]) for p in cad["points"]]
    lo = cad["min"]
    length = max(cad["length"], 0.01)
    width = max(cad["width"], 0.01)
    img = Image.new("RGBA", (size_px, size_px), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = 12
    scale = min((size_px - 2 * pad) / length, (size_px - 2 * pad) / width)
    w_px = length * scale
    h_px = width * scale
    x0 = (size_px - w_px) / 2
    y0 = (size_px - h_px) / 2

    def to_px(x, y):
        px = x0 + (x - lo[0]) * scale
        py = y0 + (y - lo[1]) * scale
        return (px, py)

    hull = convex_hull_2d(points)
    if len(hull) >= 3:
        draw.polygon([to_px(x, y) for x, y in hull], fill=(30, 120, 200, 255),
                     outline=(10, 40, 90, 255))
    else:
        for x, y in points:
            px, py = to_px(x, y)
            draw.ellipse([px - 2, py - 2, px + 2, py + 2], fill=(30, 120, 200, 255))
    draw.rectangle([x0, y0, x0 + w_px, y0 + h_px], outline=(10, 40, 90, 255), width=3)
    # Small marker at the front (+X) end so heading is visible.
    fx = x0 + w_px
    fy = y0 + h_px / 2
    draw.polygon([(fx - 14, fy - 8), (fx - 2, fy), (fx - 14, fy + 8)],
                 fill=(255, 200, 40, 255))
    img.save(out_path)
    return out_path


def write_sample_stl(path, length=0.8, width=0.6, height=0.5):
    """Write a small box STL in metres, used by tests and the smoke test."""
    x0, y0, z0 = 0.0, 0.0, 0.0
    x1, y1, z1 = length, width, height
    corners = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
               (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (0, 4, 5), (0, 5, 1),
             (1, 5, 6), (1, 6, 2), (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0)]
    with open(path, "wb") as f:
        f.write(b"\0" * 80)
        f.write(struct.pack("<I", len(faces)))
        for a, b, c in faces:
            pa, pb, pc = corners[a], corners[b], corners[c]
            ux, uy, uz = pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]
            vx, vy, vz = pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2]
            nx = uy * vz - uz * vy
            ny = uz * vx - ux * vz
            nz = ux * vy - uy * vx
            norm = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            f.write(struct.pack("<12fH", nx / norm, ny / norm, nz / norm,
                                pa[0], pa[1], pa[2], pb[0], pb[1], pb[2],
                                pc[0], pc[1], pc[2], 0))
    return path
