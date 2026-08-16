"""Additional Blender headless renders: ramp close-up, half-section
cutaway, and a ground-level "walking the ramp" shot.

Usage:
  blender --background --python render_extra.py -- <obj_path> <out_dir>

Reuses the scene setup helpers from render_scene.py (import, materials,
lighting, clip planes, axis fix -- same bugs already fixed there).
"""
import sys
import os
import math

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_scene import (clear_scene, assign_materials, setup_lighting,
                           add_camera, render_to, scene_bounds, bpy_vector)


def import_model(obj_path):
    clear_scene()
    bpy.ops.import_scene.obj(filepath=obj_path, split_mode="ON",
                              axis_forward="-Y", axis_up="Z")
    assign_materials()
    setup_lighting()


def ramp_centerline_points():
    """Recover centerline points from the ramp_ribbon strip mesh
    (vertices alternate left, right per cross-section) -- there's no
    separate path object in the OBJ, only the ribbon."""
    obj = bpy.data.objects.get("ramp_ribbon")
    if obj is None:
        return []
    mw = obj.matrix_world
    verts = [mw @ v.co for v in obj.data.vertices]
    pts = []
    for i in range(0, len(verts) - 1, 2):
        l, r = verts[i], verts[i + 1]
        pts.append(((l.x + r.x) / 2.0, (l.y + r.y) / 2.0, (l.z + r.z) / 2.0))
    return pts


def render_ramp_closeup(out_dir):
    obj = bpy.data.objects.get("ramp_ribbon")
    if obj is None:
        return
    mw = obj.matrix_world
    verts = [mw @ v.co for v in obj.data.vertices]
    # Focus on just the FIRST CLIMB, not climb+landing -- the landing
    # dwell alone sweeps dwell_turn_fraction*360 = 90 degrees of the
    # ~800m-radius circle, so including it makes "close-up" bounds as
    # big as the whole crater. Climb-only is ~50 ribbon vertices
    # (climb_steps+1 edge pairs).
    n_focus = min(len(verts), 50)
    focus = verts[:n_focus]
    min_v = [min(v[i] for v in focus) for i in range(3)]
    max_v = [max(v[i] for v in focus) for i in range(3)]
    cx = 0.5 * (min_v[0] + max_v[0])
    cy = 0.5 * (min_v[1] + max_v[1])
    cz = 0.5 * (min_v[2] + max_v[2])
    span = max(max_v[0] - min_v[0], max_v[1] - min_v[1]) or 10.0

    dist = span * 1.4
    loc = (cx - dist * 0.6, cy - dist * 0.6, cz + span * 0.6)
    cam = add_camera("RampCloseCam", loc, (cx, cy, cz))
    cam.data.lens = 45
    render_to(os.path.join(out_dir, "04_ramp_closeup.png"), cam)
    bpy.data.objects.remove(cam, do_unlink=True)


def render_ramp_flythrough(out_dir):
    """A low chase-cam along the first few switchback segments (climb
    + landing + turnaround + climb...), rather than a literal
    eye-level pedestrian shot -- at 1.7m the camera sits inside the
    zero-thickness tread surface (this is a shell/loft model, same as
    v8's own Breps, not a solid with clearance to stand in), which
    just fills the frame with one surface. Pulling back and up enough
    to clear the geometry gives a legible view of the switchback
    rhythm instead."""
    pts = ramp_centerline_points()
    if len(pts) < 100:
        return
    i = 10
    j = min(i + 90, len(pts) - 1)
    height = 15.0
    p0 = pts[i]
    p1 = pts[j]
    loc = (p0[0], p0[1], p0[2] + height)
    look = (p1[0], p1[1], p1[2])
    cam = add_camera("FlythroughCam", loc, look)
    cam.data.lens = 28
    render_to(os.path.join(out_dir, "06_ramp_flythrough.png"), cam)
    bpy.data.objects.remove(cam, do_unlink=True)


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv
    obj_path, out_dir = argv[0], argv[1]
    os.makedirs(out_dir, exist_ok=True)

    import_model(obj_path)
    render_ramp_closeup(out_dir)
    render_ramp_flythrough(out_dir)

    print("RENDER_EXTRA_OK", out_dir)


if __name__ == "__main__":
    main()
