"""Blender headless render script for the Fuller hybrid surrogate.

Usage:
  blender --background --python render_scene.py -- <obj_path> <out_dir>

Produces three screenshots: top-down plan, oblique 3/4, and a front
elevation. This is diagnostic geometry (v8's own NOTES section already
says the ramp mesh is reference/diagnostic, not boolean-cut into the
terrace mass) -- these renders answer "does the Fuller-scale crater
and ramp look right", not architectural-render quality.
"""
import math
import os
import sys

import bpy

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(_HERE)
for _p in (_HERE, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from surrogate.render_utils import (  # noqa: E402
    COLORS,
    compute_bounds,
    compute_scene_views,
    parse_render_args,
)


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection_name in ("meshes", "materials", "cameras", "lights"):
        data_coll = getattr(bpy.data, collection_name, None)
        if data_coll is None:
            continue
        for block in list(data_coll):
            if block.users == 0:
                data_coll.remove(block)


def make_material(name, color):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
    return mat


def assign_materials():
    cache = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        base_name = obj.name.split(".")[0]
        mat = cache.get(base_name)
        if mat is None:
            color = COLORS.get(base_name, (0.6, 0.6, 0.6))
            mat = make_material(base_name + "_mat", color)
            cache[base_name] = mat
        obj.data.materials.clear()
        obj.data.materials.append(mat)


def bpy_vector(co):
    from mathutils import Vector
    return Vector(co)


def scene_bounds():
    corners = []
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            corners.append(obj.matrix_world @ bpy_vector(corner))
    return compute_bounds(corners)


def setup_lighting():
    sun_data = bpy.data.lights.new(name="Sun", type="SUN")
    sun_data.energy = 3.0
    sun_obj = bpy.data.objects.new(name="Sun", object_data=sun_data)
    bpy.context.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(55), 0, math.radians(35))

    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.85, 0.87, 0.9, 1.0)
        bg.inputs[1].default_value = 1.0


def import_model(obj_path):
    """Reset the Blender scene, import a Z-up OBJ, assign materials & light."""
    clear_scene()
    # Our OBJ is authored Z-up (elevation on Z), matching Blender's own
    # native convention -- axis_forward/up here must say "no remap
    # needed", not the importer's Y-up default, or the whole model gets
    # rotated 90 degrees on import.
    bpy.ops.import_scene.obj(
        filepath=obj_path, split_mode="ON", axis_forward="-Y", axis_up="Z"
    )
    assign_materials()
    setup_lighting()


def add_camera(name, location, look_at=None, ortho=False, ortho_scale=None,
               rotation_euler=None):
    if rotation_euler is None and look_at is None:
        raise ValueError("add_camera requires either look_at or rotation_euler")
    cam_data = bpy.data.cameras.new(name)
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = location
    cam_data.clip_start = 0.1
    cam_data.clip_end = 1000000.0
    if ortho:
        cam_data.type = "ORTHO"
        if ortho_scale:
            cam_data.ortho_scale = ortho_scale

    if rotation_euler is not None:
        # Explicit Blender view rotation -- avoids to_track_quat's
        # instability when the view direction is exactly vertical
        # (straight top-down), which otherwise produced a degenerate
        # near-edge-on render instead of a plan view.
        cam_obj.rotation_euler = rotation_euler
    else:
        direction = bpy_vector(look_at) - bpy_vector(location)
        if direction.length < 1e-9:
            raise ValueError("Camera location and look_at must not coincide")
        rot_quat = direction.to_track_quat("-Z", "Y")
        cam_obj.rotation_euler = rot_quat.to_euler()
    return cam_obj


def render_to(path, camera_obj, resolution=(1600, 1200)):
    scene = bpy.context.scene
    scene.camera = camera_obj
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = resolution[0]
    scene.render.resolution_y = resolution[1]
    scene.render.filepath = path
    scene.eevee.taa_render_samples = 32
    bpy.ops.render.render(write_still=True)


def main(argv=None):
    obj_path, out_dir = parse_render_args(sys.argv if argv is None else argv)
    os.makedirs(out_dir, exist_ok=True)

    import_model(obj_path)
    min_v, max_v = scene_bounds()
    views = compute_scene_views(min_v, max_v)

    top = views["top"]
    top_cam = add_camera(
        "TopCam",
        top["location"],
        ortho=top["ortho"],
        ortho_scale=top["ortho_scale"],
        rotation_euler=top["rotation_euler"],
    )
    render_to(os.path.join(out_dir, "01_top_plan.png"), top_cam)

    obl = views["oblique"]
    obl_cam = add_camera("ObliqueCam", obl["location"], obl["look_at"])
    obl_cam.data.lens = obl["lens"]
    render_to(os.path.join(out_dir, "02_oblique.png"), obl_cam)

    front = views["front"]
    front_cam = add_camera(
        "FrontCam",
        front["location"],
        ortho=front["ortho"],
        ortho_scale=front["ortho_scale"],
        rotation_euler=front["rotation_euler"],
    )
    render_to(os.path.join(out_dir, "03_front_elevation.png"), front_cam)

    print("RENDER_OK", out_dir)


if __name__ == "__main__":
    main()
