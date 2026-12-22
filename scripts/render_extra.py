"""Additional Blender headless renders: ramp close-up and low chase-cam
along the first switchback segments.

Usage:
  blender --background --python render_extra.py -- <obj_path> <out_dir>

Reuses the scene setup helpers from render_scene.py (import, materials,
lighting, clip planes, axis fix -- same bugs already fixed there).
"""
import os
import sys

import bpy

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(_HERE)
for _p in (_HERE, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from render_scene import add_camera, import_model, render_to  # noqa: E402
from surrogate.render_utils import (  # noqa: E402
    compute_closeup_view,
    compute_flythrough_view,
    extract_ribbon_centerline,
    parse_render_args,
)


def ramp_centerline_points():
    """Recover centerline points from the ramp_ribbon strip mesh
    (vertices alternate left, right per cross-section) -- there's no
    separate path object in the OBJ, only the ribbon."""
    obj = bpy.data.objects.get("ramp_ribbon")
    if obj is None:
        return []
    mw = obj.matrix_world
    verts = [mw @ v.co for v in obj.data.vertices]
    return extract_ribbon_centerline(verts)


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
    view = compute_closeup_view(verts, max_focus_verts=50)
    if view is None:
        return
    cam = add_camera("RampCloseCam", view["location"], view["look_at"])
    cam.data.lens = view["lens"]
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
    view = compute_flythrough_view(pts, start_idx=10, look_ahead=90, height=15.0)
    if view is None:
        return
    cam = add_camera("FlythroughCam", view["location"], view["look_at"])
    cam.data.lens = view["lens"]
    render_to(os.path.join(out_dir, "06_ramp_flythrough.png"), cam)
    bpy.data.objects.remove(cam, do_unlink=True)


def main(argv=None):
    obj_path, out_dir = parse_render_args(sys.argv if argv is None else argv)
    os.makedirs(out_dir, exist_ok=True)

    import_model(obj_path)
    render_ramp_closeup(out_dir)
    render_ramp_flythrough(out_dir)

    print("RENDER_EXTRA_OK", out_dir)


if __name__ == "__main__":
    main()
