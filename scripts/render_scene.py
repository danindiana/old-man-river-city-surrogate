"""Blender headless render script for the Fuller hybrid surrogate.

Usage:
  blender --background --python render_scene.py -- <obj_path> <out_dir>

Produces three screenshots: top-down plan, oblique 3/4, and a front
elevation. This is diagnostic geometry (v8's own NOTES section already
says the ramp mesh is reference/diagnostic, not boolean-cut into the
terrace mass) -- these renders answer "does the Fuller-scale crater
and ramp look right", not architectural-render quality.
"""
import sys
import os
import math

import bpy


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes):
        if block.users == 0:
            bpy.data.meshes.remove(block)


def make_material(name, color):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
    return mat


COLORS = {
    "ext_treads": (0.72, 0.68, 0.58),
    "ext_risers": (0.55, 0.50, 0.42),
    "int_treads": (0.60, 0.65, 0.62),
    "int_risers": (0.45, 0.50, 0.47),
    "central_floor": (0.35, 0.55, 0.45),
    "residential_massing": (0.75, 0.35, 0.30),
    "ramp_ribbon": (0.85, 0.15, 0.15),
}


def assign_materials():
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        base_name = obj.name.split(".")[0]
        color = COLORS.get(base_name, (0.6, 0.6, 0.6))
        mat = make_material(base_name + "_mat", color)
        obj.data.materials.clear()
        obj.data.materials.append(mat)


def scene_bounds():
    min_v = [math.inf, math.inf, math.inf]
    max_v = [-math.inf, -math.inf, -math.inf]
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            world = obj.matrix_world @ bpy_vector(corner)
            for i in range(3):
                min_v[i] = min(min_v[i], world[i])
                max_v[i] = max(max_v[i], world[i])
    return min_v, max_v


def bpy_vector(co):
    from mathutils import Vector
    return Vector(co)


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


def add_camera(name, location, look_at=None, ortho=False, ortho_scale=None,
                rotation_euler=None):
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


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv
    obj_path, out_dir = argv[0], argv[1]
    os.makedirs(out_dir, exist_ok=True)

    clear_scene()
    # Our OBJ is authored Z-up (elevation on Z), matching Blender's own
    # native convention -- axis_forward/up here must say "no remap
    # needed", not the importer's Y-up default, or the whole model gets
    # rotated 90 degrees on import.
    bpy.ops.import_scene.obj(filepath=obj_path, split_mode="ON",
                              axis_forward="-Y", axis_up="Z")

    assign_materials()
    setup_lighting()

    min_v, max_v = scene_bounds()
    cx = 0.5 * (min_v[0] + max_v[0])
    cy = 0.5 * (min_v[1] + max_v[1])
    cz = 0.5 * (min_v[2] + max_v[2])
    span_x = max_v[0] - min_v[0]
    span_y = max_v[1] - min_v[1]
    span_z = max_v[2] - min_v[2]
    diag = math.sqrt(span_x ** 2 + span_y ** 2) or 1.0

    # Top-down plan -- rotation_euler=(0,0,0) is Blender's native
    # straight-down camera orientation (local -Z is world -Z).
    top_cam = add_camera("TopCam", (cx, cy, max_v[2] + diag),
                          ortho=True, ortho_scale=diag * 1.05,
                          rotation_euler=(0.0, 0.0, 0.0))
    render_to(os.path.join(out_dir, "01_top_plan.png"), top_cam)

    # Oblique 3/4
    obl_dist = diag * 1.1
    obl_loc = (cx + obl_dist * 0.7, cy - obl_dist * 0.7, max_v[2] + span_z * 1.5 + diag * 0.25)
    obl_cam = add_camera("ObliqueCam", obl_loc, (cx, cy, cz))
    obl_cam.data.lens = 35
    render_to(os.path.join(out_dir, "02_oblique.png"), obl_cam)

    # Front elevation -- rotation_euler=(90deg,0,0) is Blender's native
    # "front view" orientation (camera at -Y looking toward +Y).
    front_dist = diag * 1.2
    front_cam = add_camera("FrontCam", (cx, cy - front_dist, cz),
                            ortho=True,
                            ortho_scale=max(span_x, span_z * 1.4) * 1.1,
                            rotation_euler=(math.radians(90.0), 0.0, 0.0))
    render_to(os.path.join(out_dir, "03_front_elevation.png"), front_cam)

    print("RENDER_OK", out_dir)


if __name__ == "__main__":
    main()
