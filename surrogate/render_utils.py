"""Pure-Python geometry, framing, and CLI helpers shared by Blender render
scripts (`render_scene.py`, `render_extra.py`).

Kept completely independent of `bpy` / `mathutils` so camera math, bounds
computation, ribbon centerline recovery, and argument parsing can be tested
offline without Blender.
"""

import math

COLORS = {
    "ext_treads": (0.72, 0.68, 0.58),
    "ext_risers": (0.55, 0.50, 0.42),
    "int_treads": (0.60, 0.65, 0.62),
    "int_risers": (0.45, 0.50, 0.47),
    "central_floor": (0.35, 0.55, 0.45),
    "residential_massing": (0.75, 0.35, 0.30),
    "ramp_ribbon": (0.85, 0.15, 0.15),
}


def parse_render_args(argv):
    """Extract `(obj_path, out_dir)` from Blender or standalone CLI argv.

    Supports both:
      blender --background --python script.py -- <obj_path> <out_dir>
      python3 script.py <obj_path> <out_dir>
    """
    args = list(argv)
    if "--" in args:
        user_args = args[args.index("--") + 1:]
    else:
        user_args = args[1:]
    if len(user_args) < 2:
        raise ValueError(
            "Expected <obj_path> <out_dir> arguments "
            "(under Blender, pass them after `--`)."
        )
    obj_path, out_dir = user_args[0], user_args[1]
    if not obj_path or not out_dir:
        raise ValueError("Both <obj_path> and <out_dir> must be non-empty paths.")
    return obj_path, out_dir


def _as_xyz(pt):
    if hasattr(pt, "x") and hasattr(pt, "y") and hasattr(pt, "z"):
        return (float(pt.x), float(pt.y), float(pt.z))
    return (float(pt[0]), float(pt[1]), float(pt[2]))


def compute_bounds(points):
    """Compute axis-aligned `(min_v, max_v)` over a non-empty iterable of 3D points."""
    min_v = [math.inf, math.inf, math.inf]
    max_v = [-math.inf, -math.inf, -math.inf]
    count = 0
    for pt in points:
        x, y, z = _as_xyz(pt)
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
            raise ValueError(f"Non-finite coordinate in bounds calculation: ({x}, {y}, {z})")
        coords = (x, y, z)
        for i in range(3):
            if coords[i] < min_v[i]:
                min_v[i] = coords[i]
            if coords[i] > max_v[i]:
                max_v[i] = coords[i]
        count += 1
    if count == 0:
        raise ValueError("Cannot compute scene bounds: no mesh geometry found.")
    return min_v, max_v


def compute_scene_views(min_v, max_v):
    """Compute standard diagnostic camera definitions (top, oblique, front)."""
    cx = 0.5 * (min_v[0] + max_v[0])
    cy = 0.5 * (min_v[1] + max_v[1])
    cz = 0.5 * (min_v[2] + max_v[2])
    span_x = max_v[0] - min_v[0]
    span_y = max_v[1] - min_v[1]
    span_z = max_v[2] - min_v[2]
    diag = math.hypot(span_x, span_y) or 1.0

    obl_dist = diag * 1.1
    front_dist = diag * 1.2

    return {
        "top": {
            "location": (cx, cy, max_v[2] + diag),
            "ortho": True,
            "ortho_scale": diag * 1.05,
            "rotation_euler": (0.0, 0.0, 0.0),
        },
        "oblique": {
            "location": (
                cx + obl_dist * 0.7,
                cy - obl_dist * 0.7,
                max_v[2] + span_z * 1.5 + diag * 0.25,
            ),
            "look_at": (cx, cy, cz),
            "lens": 35,
        },
        "front": {
            "location": (cx, cy - front_dist, cz),
            "ortho": True,
            "ortho_scale": max(span_x, span_z * 1.4) * 1.1 or 1.0,
            "rotation_euler": (math.radians(90.0), 0.0, 0.0),
        },
    }


def extract_ribbon_centerline(verts):
    """Recover centerline `(x, y, z)` points from alternating left/right ribbon vertices."""
    pts = []
    n = len(verts)
    for i in range(0, n - 1, 2):
        lx, ly, lz = _as_xyz(verts[i])
        rx, ry, rz = _as_xyz(verts[i + 1])
        pts.append(((lx + rx) * 0.5, (ly + ry) * 0.5, (lz + rz) * 0.5))
    return pts


def compute_closeup_view(verts, max_focus_verts=50):
    """Compute closeup camera pose focusing on the initial ramp climb vertices."""
    if not verts or max_focus_verts <= 0:
        return None
    focus = [_as_xyz(v) for v in verts[:min(len(verts), max_focus_verts)]]
    min_v, max_v = compute_bounds(focus)
    cx = 0.5 * (min_v[0] + max_v[0])
    cy = 0.5 * (min_v[1] + max_v[1])
    cz = 0.5 * (min_v[2] + max_v[2])
    span = max(max_v[0] - min_v[0], max_v[1] - min_v[1]) or 10.0

    dist = span * 1.4
    loc = (cx - dist * 0.6, cy - dist * 0.6, cz + span * 0.6)
    return {
        "location": loc,
        "look_at": (cx, cy, cz),
        "lens": 45,
        "span": span,
    }


def compute_flythrough_view(pts, start_idx=10, look_ahead=90, height=15.0, min_points=100):
    """Compute chase-cam pose along the first switchback segments."""
    if len(pts) < min_points or start_idx < 0 or start_idx >= len(pts):
        return None
    target_idx = min(start_idx + look_ahead, len(pts) - 1)
    p0 = _as_xyz(pts[start_idx])
    p1 = _as_xyz(pts[target_idx])
    loc = (p0[0], p0[1], p0[2] + height)
    look = (p1[0], p1[1], p1[2])
    if math.dist(loc, look) < 1e-9:
        return None
    return {
        "location": loc,
        "look_at": look,
        "lens": 28,
    }
