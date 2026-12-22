#!/usr/bin/env python3
"""Picturesque architectural Blender EEVEE renderer for Old Man River's City.

Generates a gallery of high-resolution (1920x1080) architectural renders using
Blender EEVEE (OpenGL rasterizer with 4K cascaded shadows, contact shadows,
GTAO ambient occlusion, screen-space reflections, translucent ETFE sky-umbrella
glazing, procedural apartment glazing/pilaster facades, St. Louis riverfront
skyline context, and 64-sample TAA). Runs cleanly in seconds per frame without
touching CUDA/compute GPU queues (leaves background GPU workloads undisturbed).

Usage:
  DISPLAY=:0 blender --background --python render_picturesque.py -- [out_dir]
"""

import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageEnhance, ImageFilter

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(_HERE)
for _p in (_HERE, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from surrogate import architecture as arch  # noqa: E402
from surrogate import export  # noqa: E402
from surrogate import preset as preset_mod  # noqa: E402
from surrogate.render_utils import compute_bounds, extract_ribbon_centerline  # noqa: E402


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for coll_name in ("meshes", "materials", "cameras", "lights", "worlds"):
        coll = getattr(bpy.data, coll_name, None)
        if coll is not None:
            for block in list(coll):
                if block.users == 0:
                    coll.remove(block)


def _add_noise_variation(nt, bsdf, base_rgb, dark_rgb, scale=0.025, roughness=0.75,
                         bump_strength=0.08):
    """Attach procedural 3D noise color + subtle surface bump to a Principled BSDF."""
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.6

    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.inputs["Color1"].default_value = (*dark_rgb, 1.0)
    mix.inputs["Color2"].default_value = (*base_rgb, 1.0)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.25

    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], mix.inputs["Fac"])
    nt.links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = roughness


def _build_apartment_facade_material():
    """Procedural terraced apartment facade with warm limestone pilasters,
    reflective recessed glass window bands, and varied golden-hour interior glow."""
    m = bpy.data.materials.new(name="residential_massing_mat")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tex_coord.outputs["Object"], sep.inputs["Vector"])

    # Horizontal window band within each 3.048 m (10 ft) story height
    z_mod = nt.nodes.new("ShaderNodeMath")
    z_mod.operation = "MODULO"
    z_mod.inputs[1].default_value = 3.048
    nt.links.new(sep.outputs["Z"], z_mod.inputs[0])

    z_low = nt.nodes.new("ShaderNodeMath")
    z_low.operation = "GREATER_THAN"
    z_low.inputs[1].default_value = 0.55
    nt.links.new(z_mod.outputs["Value"], z_low.inputs[0])

    z_high = nt.nodes.new("ShaderNodeMath")
    z_high.operation = "LESS_THAN"
    z_high.inputs[1].default_value = 2.55
    nt.links.new(z_mod.outputs["Value"], z_high.inputs[0])

    z_band = nt.nodes.new("ShaderNodeMath")
    z_band.operation = "MULTIPLY"
    nt.links.new(z_low.outputs["Value"], z_band.inputs[0])
    nt.links.new(z_high.outputs["Value"], z_band.inputs[1])

    # Vertical bay mullions via high-frequency Brick/Wave texture in XY
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.rings_direction = "SPHERICAL"
    # Use Manhattan-like 3D brick pattern in XY+Z for crisp rhythmic apartment bays
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 0.14
    brick.inputs["Mortar Size"].default_value = 0.08
    brick.inputs["Mortar Smooth"].default_value = 0.05
    brick.inputs["Brick Width"].default_value = 1.6
    brick.inputs["Row Height"].default_value = 0.427  # ~3.05 m / scale
    brick.inputs["Color1"].default_value = (1.0, 1.0, 1.0, 1.0)
    brick.inputs["Color2"].default_value = (1.0, 1.0, 1.0, 1.0)
    brick.inputs["Mortar"].default_value = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(tex_coord.outputs["Object"], brick.inputs["Vector"])

    # Combine horizontal story window band + vertical bay aperture -> is_glass mask
    inv_mortar = nt.nodes.new("ShaderNodeMath")
    inv_mortar.operation = "SUBTRACT"
    inv_mortar.inputs[0].default_value = 1.0
    nt.links.new(brick.outputs["Fac"], inv_mortar.inputs[1])

    glass_mask = nt.nodes.new("ShaderNodeMath")
    glass_mask.operation = "MULTIPLY"
    nt.links.new(z_band.outputs["Value"], glass_mask.inputs[0])
    nt.links.new(inv_mortar.outputs["Value"], glass_mask.inputs[1])

    # Architectural color: warm terracotta-sandstone mullions vs deep sky-tinted glass
    color_mix = nt.nodes.new("ShaderNodeMixRGB")
    color_mix.inputs["Color1"].default_value = (0.58, 0.44, 0.34, 1.0)  # warm limestone-terracotta
    color_mix.inputs["Color2"].default_value = (0.08, 0.13, 0.19, 1.0)  # architectural glazing
    nt.links.new(glass_mask.outputs["Value"], color_mix.inputs["Fac"])
    nt.links.new(color_mix.outputs["Color"], bsdf.inputs["Base Color"])

    # Roughness: 0.72 matte stone pilasters vs 0.09 glossy architectural glass
    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.clamp = True
    rough_map.inputs["From Min"].default_value = 0.0
    rough_map.inputs["From Max"].default_value = 1.0
    rough_map.inputs["To Min"].default_value = 0.72
    rough_map.inputs["To Max"].default_value = 0.09
    nt.links.new(glass_mask.outputs["Value"], rough_map.inputs["Value"])
    nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Subtle warm interior apartment lighting (varies per apartment bay via Voronoi)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 0.11
    nt.links.new(tex_coord.outputs["Object"], vor.inputs["Vector"])

    lit_thresh = nt.nodes.new("ShaderNodeMapRange")
    lit_thresh.clamp = True
    lit_thresh.inputs["From Min"].default_value = 0.52
    lit_thresh.inputs["From Max"].default_value = 0.85
    lit_thresh.inputs["To Min"].default_value = 0.0
    lit_thresh.inputs["To Max"].default_value = 0.55
    nt.links.new(vor.outputs["Distance"], lit_thresh.inputs["Value"])

    em_strength = nt.nodes.new("ShaderNodeMath")
    em_strength.operation = "MULTIPLY"
    nt.links.new(glass_mask.outputs["Value"], em_strength.inputs[0])
    nt.links.new(lit_thresh.outputs["Result"], em_strength.inputs[1])

    bsdf.inputs["Emission"].default_value = (1.0, 0.76, 0.42, 1.0)
    nt.links.new(em_strength.outputs["Value"], bsdf.inputs["Emission Strength"])
    bsdf.inputs["Specular"].default_value = 0.75
    return m


def _build_floodplain_terrain_material():
    """Multi-scale Midwest river-valley landscape (woodland groves, fields, soil)."""
    m = bpy.data.materials.new(name="terrain_mat")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")

    # Large-scale patchwork (fields & river-valley woods)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 0.00085
    nt.links.new(tex_coord.outputs["Object"], vor.inputs["Vector"])

    # Fine-scale woodland / grass canopy noise
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.0055
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.65
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    mix_fac = nt.nodes.new("ShaderNodeMixRGB")
    mix_fac.inputs["Fac"].default_value = 0.52
    nt.links.new(vor.outputs["Color"], mix_fac.inputs["Color1"])
    nt.links.new(noise.outputs["Fac"], mix_fac.inputs["Color2"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elts = ramp.color_ramp.elements
    elts[0].position = 0.18
    elts[0].color = (0.045, 0.115, 0.040, 1.0)  # deep riparian forest
    elts[1].position = 0.48
    elts[1].color = (0.095, 0.185, 0.068, 1.0)  # lush prairie green
    e2 = ramp.color_ramp.elements.new(0.72)
    e2.color = (0.175, 0.235, 0.095, 1.0)       # sunlit golden-olive meadow
    e3 = ramp.color_ramp.elements.new(0.92)
    e3.color = (0.240, 0.220, 0.140, 1.0)       # harvested Midwest farmland
    nt.links.new(mix_fac.outputs["Color"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.24
    bump.inputs["Distance"].default_value = 1.2
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.92
    return m


def build_materials():
    """Create rich architectural PBR materials tuned for Blender EEVEE."""
    mats = {}

    def new_bsdf(name):
        m = bpy.data.materials.new(name=name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        return m, nt, bsdf

    # 1. Warm architectural travertine treads
    m, nt, b = new_bsdf("ext_treads_mat")
    _add_noise_variation(
        nt, b, (0.76, 0.70, 0.61), (0.58, 0.52, 0.44),
        scale=0.015, roughness=0.74, bump_strength=0.06,
    )
    mats["ext_treads"] = m

    # 2. Sun-warmed limestone risers (fallback when residential_massing hidden)
    m, nt, b = new_bsdf("ext_risers_mat")
    _add_noise_variation(
        nt, b, (0.54, 0.48, 0.40), (0.38, 0.33, 0.27),
        scale=0.03, roughness=0.70, bump_strength=0.08,
    )
    mats["ext_risers"] = m

    # 3. Lush hanging terrace greenery & park trees
    m, nt, b = new_bsdf("ext_planters_mat")
    _add_noise_variation(
        nt, b, (0.11, 0.31, 0.08), (0.04, 0.16, 0.035),
        scale=0.20, roughness=0.88, bump_strength=0.22,
    )
    mats["ext_planters"] = m
    mats["int_planters"] = m

    m, nt, b = new_bsdf("park_trees_mat")
    _add_noise_variation(
        nt, b, (0.09, 0.27, 0.07), (0.035, 0.13, 0.03),
        scale=0.14, roughness=0.90, bump_strength=0.28,
    )
    mats["park_trees"] = m

    # 4. Interior terraced civic bowl (warm travertine-limestone & sage risers)
    m, nt, b = new_bsdf("int_treads_mat")
    _add_noise_variation(
        nt, b, (0.72, 0.69, 0.61), (0.54, 0.52, 0.45),
        scale=0.02, roughness=0.72, bump_strength=0.05,
    )
    mats["int_treads"] = m

    m, nt, b = new_bsdf("int_risers_mat")
    _add_noise_variation(
        nt, b, (0.46, 0.46, 0.41), (0.30, 0.32, 0.29),
        scale=0.035, roughness=0.70, bump_strength=0.08,
    )
    mats["int_risers"] = m

    # 5. Central floor park meadow
    m, nt, b = new_bsdf("central_floor_mat")
    _add_noise_variation(
        nt, b, (0.14, 0.36, 0.12), (0.06, 0.21, 0.06),
        scale=0.03, roughness=0.88, bump_strength=0.16,
    )
    mats["central_floor"] = m

    # 6. Central reflecting lagoon & Mississippi River (deep natural reflective water)
    for key, base_c, dark_c, scale in (
        ("central_water", (0.025, 0.12, 0.19), (0.012, 0.065, 0.115), 0.16),
        ("river", (0.028, 0.085, 0.135), (0.015, 0.050, 0.085), 0.035),
    ):
        m, nt, b = new_bsdf(f"{key}_mat")
        _add_noise_variation(
            nt, b, base_c, dark_c, scale=scale, roughness=0.05, bump_strength=0.07
        )
        b.inputs["Specular"].default_value = 0.95
        b.inputs["Clearcoat"].default_value = 1.0
        b.inputs["Clearcoat Roughness"].default_value = 0.03
        mats[key] = m

    # 7. Civic pavilion (warm sandstone + champagne bronze)
    m, nt, b = new_bsdf("civic_pavilion_mat")
    _add_noise_variation(
        nt, b, (0.82, 0.72, 0.56), (0.64, 0.55, 0.41),
        scale=0.05, roughness=0.45, bump_strength=0.04,
    )
    mats["civic_pavilion"] = m

    # 8. Terraced residential bays (architectural glazing + warm limestone mullions + sunset glow)
    mats["residential_massing"] = _build_apartment_facade_material()

    # 9. Switchback ramp promenade (architectural warm terracotta-coral stone)
    m, nt, b = new_bsdf("ramp_ribbon_mat")
    _add_noise_variation(
        nt, b, (0.78, 0.26, 0.16), (0.60, 0.18, 0.11),
        scale=0.08, roughness=0.62, bump_strength=0.06,
    )
    mats["ramp_ribbon"] = m

    # 10. Geodesic dome struts (brushed warm titanium-champagne alloy)
    m, nt, b = new_bsdf("dome_frame_mat")
    b.inputs["Base Color"].default_value = (0.86, 0.83, 0.77, 1.0)
    b.inputs["Metallic"].default_value = 0.76
    b.inputs["Roughness"].default_value = 0.24
    mats["dome_frame"] = m

    # 11. Geodesic translucent ETFE sky-umbrella glazing (EEVEE alpha-blended, shadowless)
    m, nt, b = new_bsdf("dome_glazing_mat")
    m.blend_method = "BLEND"
    m.shadow_method = "NONE"
    m.show_transparent_back = False
    b.inputs["Base Color"].default_value = (0.76, 0.90, 0.99, 1.0)
    b.inputs["Specular"].default_value = 0.95
    b.inputs["Roughness"].default_value = 0.07
    b.inputs["Clearcoat"].default_value = 1.0
    b.inputs["Clearcoat Roughness"].default_value = 0.04

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.28
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.clamp = True
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = 0.07
    mr.inputs["To Max"].default_value = 0.30
    nt.links.new(lw.outputs["Facing"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], b.inputs["Alpha"])
    mats["dome_glazing"] = m

    # 12. Alluvial floodplain landscape (multi-scale Midwest valley)
    mats["terrain"] = _build_floodplain_terrain_material()

    # 13. Transit boulevards (warm architectural granite asphalt)
    m, nt, b = new_bsdf("transit_roads_mat")
    _add_noise_variation(
        nt, b, (0.26, 0.26, 0.27), (0.18, 0.18, 0.19),
        scale=0.05, roughness=0.80, bump_strength=0.05,
    )
    mats["transit_roads"] = m

    # 14. Gateway Arch (brushed stainless steel)
    m, nt, b = new_bsdf("gateway_arch_mat")
    b.inputs["Base Color"].default_value = (0.93, 0.94, 0.96, 1.0)
    b.inputs["Metallic"].default_value = 0.88
    b.inputs["Roughness"].default_value = 0.16
    mats["gateway_arch"] = m

    # 15. St. Louis downtown skyline towers (warm sunset architectural glass/limestone)
    m, nt, b = new_bsdf("stl_skyline_mat")
    _add_noise_variation(
        nt, b, (0.46, 0.48, 0.52), (0.28, 0.31, 0.36),
        scale=0.04, roughness=0.32, bump_strength=0.05,
    )
    b.inputs["Metallic"].default_value = 0.35
    mats["stl_skyline"] = m

    return mats


def setup_golden_hour_world(
    sun_elevation_deg=17.0,
    sun_azimuth_deg=-26.0,
    sun_energy=4.6,
    sky_strength=0.92,
    studio_neutral=False,
):
    """Set up golden-hour twilight sky with dramatic horizon-to-zenith gradient & clouds."""
    for obj in list(bpy.data.objects):
        if obj.type == "LIGHT":
            bpy.data.objects.remove(obj, do_unlink=True)

    # 1. Primary SUN lamp with 4.2 km shadow cascades + crisp contact shadows
    sun_data = bpy.data.lights.new(name="GoldenSun", type="SUN")
    sun_data.energy = sun_energy
    sun_data.color = (1.0, 0.96, 0.90) if studio_neutral else (1.0, 0.83, 0.60)
    sun_data.angle = math.radians(1.5)
    sun_data.use_shadow = True
    sun_data.shadow_cascade_count = 4
    sun_data.shadow_cascade_max_distance = 4500.0
    sun_data.shadow_cascade_fade = 0.15
    sun_data.shadow_cascade_exponent = 0.85
    sun_data.shadow_buffer_bias = 0.16
    sun_data.use_contact_shadow = True
    sun_data.contact_shadow_distance = 4.0
    sun_data.contact_shadow_thickness = 0.6

    sun_obj = bpy.data.objects.new(name="GoldenSun", object_data=sun_data)
    bpy.context.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (
        math.radians(90.0 - sun_elevation_deg),
        0.0,
        math.radians(sun_azimuth_deg),
    )

    rx = math.radians(90.0 - sun_elevation_deg)
    rz = math.radians(sun_azimuth_deg)
    sun_dir = Vector((math.sin(rx) * math.sin(rz), -math.sin(rx) * math.cos(rz), math.cos(rx)))
    sun_dir.normalize()

    # 2. Cool azure sky-fill bounce light (opposite azimuth, shadowless)
    fill_data = bpy.data.lights.new(name="SkyFill", type="SUN")
    fill_data.energy = 1.05 if studio_neutral else 0.88
    fill_data.color = (0.78, 0.86, 1.0) if studio_neutral else (0.50, 0.72, 1.0)
    fill_data.use_shadow = False
    fill_obj = bpy.data.objects.new(name="SkyFill", object_data=fill_data)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = (
        math.radians(46.0),
        0.0,
        math.radians((sun_azimuth_deg + 165.0) % 360.0),
    )

    # 3. Subtle warm golden rim bounce
    if not studio_neutral:
        rim_data = bpy.data.lights.new(name="HorizonBounce", type="SUN")
        rim_data.energy = 0.40
        rim_data.color = (1.0, 0.75, 0.50)
        rim_data.use_shadow = False
        rim_obj = bpy.data.objects.new(name="HorizonBounce", object_data=rim_data)
        bpy.context.collection.objects.link(rim_obj)
        rim_obj.rotation_euler = (
            math.radians(78.0),
            0.0,
            math.radians((sun_azimuth_deg + 90.0) % 360.0),
        )

    # 4. Procedural horizon-to-zenith golden-hour sky dome with delicate wispy clouds
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("GoldenHourWorld")
        bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")

    if studio_neutral:
        bg.inputs["Color"].default_value = (0.93, 0.94, 0.96, 1.0)
        bg.inputs["Strength"].default_value = 0.88
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
        return

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    # Tight Z mapping [0.0, 0.24] ensures rich sunset-to-azure transition even in aerial views!
    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.clamp = True
    map_r.inputs["From Min"].default_value = -0.01
    map_r.inputs["From Max"].default_value = 0.24

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elts = ramp.color_ramp.elements
    elts[0].position = 0.00
    elts[0].color = (0.98, 0.64, 0.34, 1.0)  # glowing golden-amber horizon
    elts[1].position = 0.28
    elts[1].color = (0.92, 0.74, 0.62, 1.0)  # warm apricot-rose twilight mist
    e2 = ramp.color_ramp.elements.new(0.62)
    e2.color = (0.36, 0.56, 0.84, 1.0)       # Midwest sky blue
    e3 = ramp.color_ramp.elements.new(1.00)
    e3.color = (0.12, 0.26, 0.54, 1.0)       # deep zenith cobalt

    # Subtle stretched sunset cirrus clouds
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.6, 1.6, 10.0)
    clouds = nt.nodes.new("ShaderNodeTexNoise")
    clouds.inputs["Scale"].default_value = 4.2
    clouds.inputs["Detail"].default_value = 6.0
    clouds.inputs["Roughness"].default_value = 0.62

    cloud_mask = nt.nodes.new("ShaderNodeMapRange")
    cloud_mask.clamp = True
    cloud_mask.inputs["From Min"].default_value = 0.56
    cloud_mask.inputs["From Max"].default_value = 0.78
    cloud_mask.inputs["To Min"].default_value = 0.0
    cloud_mask.inputs["To Max"].default_value = 0.38

    # Fade clouds out near the very bottom horizon so haze stays silky smooth
    alt_fade = nt.nodes.new("ShaderNodeMapRange")
    alt_fade.clamp = True
    alt_fade.inputs["From Min"].default_value = 0.02
    alt_fade.inputs["From Max"].default_value = 0.14

    cloud_fac = nt.nodes.new("ShaderNodeMath")
    cloud_fac.operation = "MULTIPLY"

    mix_clouds = nt.nodes.new("ShaderNodeMixRGB")
    mix_clouds.inputs["Color2"].default_value = (1.0, 0.84, 0.66, 1.0)

    # Warm directional solar aura along sun_dir
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (sun_dir.x, sun_dir.y, sun_dir.z)

    sun_map = nt.nodes.new("ShaderNodeMapRange")
    sun_map.clamp = True
    sun_map.inputs["From Min"].default_value = 0.72
    sun_map.inputs["From Max"].default_value = 0.998
    sun_map.inputs["To Min"].default_value = 0.0
    sun_map.inputs["To Max"].default_value = 0.55

    sun_pow = nt.nodes.new("ShaderNodeMath")
    sun_pow.operation = "POWER"
    sun_pow.inputs[1].default_value = 3.0

    mix_sun = nt.nodes.new("ShaderNodeMixRGB")
    mix_sun.blend_type = "ADD"
    mix_sun.inputs["Color2"].default_value = (1.0, 0.80, 0.48, 1.0)

    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], ramp.inputs["Fac"])

    nt.links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], clouds.inputs["Vector"])
    nt.links.new(clouds.outputs["Fac"], cloud_mask.inputs["Value"])
    nt.links.new(sep.outputs["Z"], alt_fade.inputs["Value"])
    nt.links.new(cloud_mask.outputs["Result"], cloud_fac.inputs[0])
    nt.links.new(alt_fade.outputs["Result"], cloud_fac.inputs[1])
    nt.links.new(cloud_fac.outputs["Value"], mix_clouds.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix_clouds.inputs["Color1"])

    nt.links.new(tex_coord.outputs["Generated"], dot.inputs[0])
    nt.links.new(dot.outputs["Value"], sun_map.inputs["Value"])
    nt.links.new(sun_map.outputs["Result"], sun_pow.inputs[0])
    nt.links.new(sun_pow.outputs["Value"], mix_sun.inputs["Fac"])
    nt.links.new(mix_clouds.outputs["Color"], mix_sun.inputs["Color1"])

    bg.inputs["Strength"].default_value = sky_strength
    nt.links.new(mix_sun.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def setup_eevee(samples=64, res=(1920, 1080), use_bloom=True):
    """Configure high-quality architectural EEVEE settings."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "8"

    ee = scene.eevee
    ee.taa_render_samples = samples
    ee.shadow_cascade_size = "4096"
    ee.shadow_cube_size = "2048"
    ee.use_shadow_high_bitdepth = True
    ee.use_soft_shadows = True

    ee.use_gtao = True
    ee.gtao_distance = 18.0
    ee.gtao_factor = 1.45
    ee.gtao_quality = 0.75
    ee.use_gtao_bent_normals = True
    ee.use_gtao_bounce = True

    ee.use_ssr = True
    ee.use_ssr_refraction = True
    ee.ssr_quality = 0.75
    ee.ssr_thickness = 2.0
    ee.ssr_max_roughness = 0.45

    ee.use_bloom = use_bloom
    ee.bloom_threshold = 0.90
    ee.bloom_knee = 0.55
    ee.bloom_radius = 5.5
    ee.bloom_intensity = 0.045


def load_meshes_to_blender(named_meshes, mats):
    """Create Blender mesh objects directly from surrogate Mesh objects."""
    objs = {}
    for name, mesh in named_meshes.items():
        if not mesh.vertices or not mesh.faces:
            continue
        me = bpy.data.meshes.new(name)
        me.from_pydata(mesh.vertices, [], mesh.faces)
        me.update()
        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)
        use_smooth = name in (
            "dome_glazing", "terrain", "river", "central_water", "gateway_arch"
        )
        for poly in me.polygons:
            poly.use_smooth = use_smooth
        if name in mats:
            obj.data.materials.append(mats[name])
        objs[name] = obj
    return objs


def add_camera(name, location, look_at=None, lens=35.0, ortho=False,
               ortho_scale=None, rotation_euler=None):
    cam_data = bpy.data.cameras.new(name)
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = location
    cam_data.clip_start = 0.5
    cam_data.clip_end = 100000.0
    cam_data.lens = lens
    if ortho:
        cam_data.type = "ORTHO"
        if ortho_scale:
            cam_data.ortho_scale = ortho_scale
    if rotation_euler is not None:
        cam_obj.rotation_euler = rotation_euler
    else:
        direction = Vector(look_at) - Vector(location)
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam_obj


def polish_render(png_path, warm_grade=True, contrast=1.08, saturation=1.10):
    """Subtle photographic grade + clarity pass (preserves true lighting)."""
    img = Image.open(png_path).convert("RGB")
    arr = np.asarray(img, dtype=np.float32) / 255.0
    mean_lum = float(arr.mean())
    if mean_lum < 0.02:
        raise RuntimeError(f"Rendered frame {png_path} is nearly black (mean={mean_lum:.4f})")

    if warm_grade:
        gain = np.array([1.03, 1.00, 0.96], dtype=np.float32)
        arr = np.clip(arr * gain, 0.0, 1.0)
        arr = np.clip(arr + 0.035 * np.sin(math.pi * arr) * (arr - 0.5), 0.0, 1.0)
        img = Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8))

    if contrast != 1.0:
        img = ImageEnhance.Contrast(img).enhance(contrast)
    if saturation != 1.0:
        img = ImageEnhance.Color(img).enhance(saturation)
    img = img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=45, threshold=3))
    img.save(png_path, optimize=True)
    return mean_lum


def render_view(out_path, cam, samples=64, res=(1920, 1080),
                use_bloom=True, warm_grade=True, contrast=1.08, saturation=1.10):
    setup_eevee(samples=samples, res=res, use_bloom=use_bloom)
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    lum = polish_render(
        out_path, warm_grade=warm_grade, contrast=contrast, saturation=saturation
    )
    print(f"RENDERED: {out_path} (mean_lum={lum:.3f})")


def main(argv=None):
    args = list(sys.argv if argv is None else argv)
    user_args = args[args.index("--") + 1:] if "--" in args else []
    out_dir = (
        user_args[0]
        if user_args
        else os.path.join(preset_mod.OUTPUT_DIR, "renders")
    )
    os.makedirs(out_dir, exist_ok=True)

    preset = arch.get_architectural_preset()
    print("Building high-res 50x50 architectural surrogate (ring_n=256)...")
    named_meshes, path_pts, report = arch.build_architectural_surrogate(
        preset, ring_n=256, include_dome=True, include_context=True
    )
    print(f"Built {report['total_faces']:,} faces across {len(named_meshes)} layers.")

    cad_layers = {
        k: v for k, v in named_meshes.items()
        if k not in ("terrain", "river", "transit_roads", "gateway_arch", "stl_skyline")
    }
    arch_obj = os.path.join(os.path.dirname(out_dir), "fuller_architectural_50x50.obj")
    export.write_obj(cad_layers, arch_obj)
    print(f"Exported architectural OBJ: {arch_obj}")

    clear_scene()
    mats = build_materials()
    objs = load_meshes_to_blender(named_meshes, mats)

    # Hide plain ext_risers when residential_massing is active so there is zero
    # coplanar overlap on the 50 exterior apartment facades.
    if "ext_risers" in objs and "residential_massing" in objs:
        objs["ext_risers"].hide_render = True

    # ── HERO 1: Golden-Hour Aerial Hero View (Crater + Dome + Mississippi + Arch + Skyline) ──
    setup_golden_hour_world(
        sun_elevation_deg=15.0, sun_azimuth_deg=-26.0, sun_energy=4.8, sky_strength=0.92
    )
    cam_hero1 = add_camera(
        "Hero1GoldenAerial",
        location=(1360.0, -1240.0, 395.0),
        look_at=(-280.0, 110.0, 88.0),
        lens=31.0,
    )
    render_view(
        os.path.join(out_dir, "hero_01_golden_hour_aerial.png"),
        cam_hero1, samples=64, res=(1920, 1080),
        use_bloom=True, warm_grade=True, contrast=1.08, saturation=1.12,
    )

    # ── HERO 2: Interior Crater Amphitheater & Central Park under Geodesic Canopy ──
    # Position inside open crater air: r = 325 m -> interior terrace below is at z ~ 106 m,
    # geodesic dome canopy overhead is at z ~ 186 m -> z = 142 m has unobstructed panoramic view!
    setup_golden_hour_world(
        sun_elevation_deg=26.0, sun_azimuth_deg=-42.0, sun_energy=4.6, sky_strength=0.98
    )
    cam_hero2 = add_camera(
        "Hero2CraterInterior",
        location=(235.0, -225.0, 142.0),
        look_at=(-115.0, 95.0, 62.0),
        lens=20.0,
    )
    render_view(
        os.path.join(out_dir, "hero_02_crater_amphitheater.png"),
        cam_hero2, samples=64, res=(1920, 1080),
        use_bloom=True, warm_grade=True, contrast=1.08, saturation=1.10,
    )

    # ── HERO 3: Architectural Terrace Promenade & Z-Fight-Free Switchback Closeup ──
    ribbon_verts = named_meshes["ramp_ribbon"].vertices
    pts = extract_ribbon_centerline(ribbon_verts)
    p0 = pts[10]
    p1 = pts[95]
    r0 = math.hypot(p0[0], p0[1])
    ux, uy = p0[0] / max(r0, 1e-6), p0[1] / max(r0, 1e-6)
    setup_golden_hour_world(
        sun_elevation_deg=19.0, sun_azimuth_deg=118.0, sun_energy=4.5, sky_strength=0.92
    )
    cam_hero3 = add_camera(
        "Hero3Promenade",
        location=(p0[0] + ux * 42.0, p0[1] + uy * 42.0, p0[2] + 28.0),
        look_at=(p1[0], p1[1], p1[2] + 9.0),
        lens=26.0,
    )
    render_view(
        os.path.join(out_dir, "hero_03_terrace_promenade.png"),
        cam_hero3, samples=64, res=(1920, 1080),
        use_bloom=True, warm_grade=True, contrast=1.08, saturation=1.10,
    )

    # ── HERO 4: Open Crater Architectural Overview (Dome Hidden — Pure Geometry) ──
    for k in ("dome_frame", "dome_glazing"):
        if k in objs:
            objs[k].hide_render = True
    setup_golden_hour_world(
        sun_elevation_deg=26.0, sun_azimuth_deg=-34.0, sun_energy=4.6, sky_strength=0.92
    )
    cam_hero4 = add_camera(
        "Hero4OpenOverview",
        location=(1280.0, -1180.0, 820.0),
        look_at=(-140.0, 40.0, 48.0),
        lens=36.0,
    )
    render_view(
        os.path.join(out_dir, "hero_04_open_crater_overview.png"),
        cam_hero4, samples=64, res=(1920, 1080),
        use_bloom=False, warm_grade=True, contrast=1.08, saturation=1.10,
    )

    # ── REFRESH DIAGNOSTIC RENDERS (Clean, Z-Fight-Free, High-Res) ──
    for k in ("terrain", "river", "transit_roads", "gateway_arch", "stl_skyline"):
        if k in objs:
            objs[k].hide_render = True
    setup_golden_hour_world(
        sun_elevation_deg=48.0, sun_azimuth_deg=-35.0, sun_energy=3.8,
        sky_strength=0.90, studio_neutral=True,
    )
    min_v, max_v = compute_bounds(named_meshes["ext_treads"].vertices)
    cx = 0.5 * (min_v[0] + max_v[0])
    cy = 0.5 * (min_v[1] + max_v[1])
    diag = math.hypot(max_v[0] - min_v[0], max_v[1] - min_v[1])

    cam_top = add_camera(
        "DiagTop", (cx, cy, max_v[2] + diag),
        ortho=True, ortho_scale=diag * 1.06, rotation_euler=(0.0, 0.0, 0.0),
    )
    render_view(
        os.path.join(out_dir, "01_top_plan.png"),
        cam_top, samples=48, res=(1600, 1200),
        use_bloom=False, warm_grade=False, contrast=1.05, saturation=1.04,
    )

    # Refresh 06_ramp_flythrough with z-fight-free 256-seg terraces + apartment facades
    setup_golden_hour_world(
        sun_elevation_deg=22.0, sun_azimuth_deg=118.0, sun_energy=4.4, sky_strength=0.92
    )
    render_view(
        os.path.join(out_dir, "06_ramp_flythrough.png"),
        cam_hero3, samples=48, res=(1600, 1200),
        use_bloom=False, warm_grade=True, contrast=1.06, saturation=1.06,
    )

    print("PICTURESQUE_GALLERY_OK", out_dir)


if __name__ == "__main__":
    main()
