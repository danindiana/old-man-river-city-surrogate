#!/usr/bin/env python3
"""Picturesque architectural Blender EEVEE renderer for Old Man River's City.

Generates a magazine-grade architectural visualization gallery (1920x1080) using
Blender EEVEE with:
  - 4K cascaded sun shadows + architectural contact shadows + GTAO + SSR
  - True golden-hour chiaroscuro lighting (warm molten sunlight vs cool azure
    shadows) PLUS a twilight blue-hour illuminated hero view
  - Camera-distance atmospheric aerial perspective haze across the Mississippi
    River valley & St. Louis downtown skyline
  - Stochastic multi-species terrace & riverfront broadleaf trees, woody bark
    trunks, cedar shade pergolas, varied canvas patio awnings, and procedural
    glazing/pilaster apartment facades with warm glowing interiors
  - Multi-stage photographic bloom, highlight roll-off, and subtle lens vignette

Usage:
  DISPLAY=:0 blender --background --python scripts/render_picturesque.py -- [out_dir]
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
    noise.inputs["Detail"].default_value = 7.0
    noise.inputs["Roughness"].default_value = 0.62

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


def _attach_atmospheric_haze(mat, haze_rgb=(0.94, 0.72, 0.50),
                             start_m=1850.0, end_m=9500.0, max_haze=0.68):
    """Blend distant geometry smoothly into warm atmospheric aerial perspective."""
    nt = mat.node_tree
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out is None or not out.inputs["Surface"].links:
        return
    src_socket = out.inputs["Surface"].links[0].from_socket

    cam_data = nt.nodes.new("ShaderNodeCameraData")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.clamp = True
    mr.inputs["From Min"].default_value = start_m
    mr.inputs["From Max"].default_value = end_m
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = max_haze

    # Smooth quadratic rolloff so close/midground stays razor-sharp
    pow_n = nt.nodes.new("ShaderNodeMath")
    pow_n.operation = "POWER"
    pow_n.inputs[1].default_value = 1.35

    haze_em = nt.nodes.new("ShaderNodeEmission")
    haze_em.inputs["Color"].default_value = (*haze_rgb, 1.0)
    haze_em.inputs["Strength"].default_value = 0.92

    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(cam_data.outputs["View Z Depth"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], pow_n.inputs[0])
    nt.links.new(pow_n.outputs["Value"], mix_sh.inputs["Fac"])
    nt.links.new(src_socket, mix_sh.inputs[1])
    nt.links.new(haze_em.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])


def _build_apartment_facade_material(emission_boost=0.85):
    """Procedural terraced apartment facade with warm limestone pilasters,
    dark architectural aluminum window frames, reflective glazing, and
    warm golden-hour / dusk apartment interior lighting."""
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
    z_low.inputs[1].default_value = 0.48
    nt.links.new(z_mod.outputs["Value"], z_low.inputs[0])

    z_high = nt.nodes.new("ShaderNodeMath")
    z_high.operation = "LESS_THAN"
    z_high.inputs[1].default_value = 2.62
    nt.links.new(z_mod.outputs["Value"], z_high.inputs[0])

    z_band = nt.nodes.new("ShaderNodeMath")
    z_band.operation = "MULTIPLY"
    nt.links.new(z_low.outputs["Value"], z_band.inputs[0])
    nt.links.new(z_high.outputs["Value"], z_band.inputs[1])

    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 0.14
    brick.inputs["Mortar Size"].default_value = 0.075
    brick.inputs["Mortar Smooth"].default_value = 0.03
    brick.inputs["Brick Width"].default_value = 1.65
    brick.inputs["Row Height"].default_value = 0.427
    brick.inputs["Color1"].default_value = (1.0, 1.0, 1.0, 1.0)
    brick.inputs["Color2"].default_value = (1.0, 1.0, 1.0, 1.0)
    brick.inputs["Mortar"].default_value = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(tex_coord.outputs["Object"], brick.inputs["Vector"])

    inv_mortar = nt.nodes.new("ShaderNodeMath")
    inv_mortar.operation = "SUBTRACT"
    inv_mortar.inputs[0].default_value = 1.0
    nt.links.new(brick.outputs["Fac"], inv_mortar.inputs[1])

    glass_mask = nt.nodes.new("ShaderNodeMath")
    glass_mask.operation = "MULTIPLY"
    nt.links.new(z_band.outputs["Value"], glass_mask.inputs[0])
    nt.links.new(inv_mortar.outputs["Value"], glass_mask.inputs[1])

    # Subtle limestone color noise on pilasters
    stone_noise = nt.nodes.new("ShaderNodeTexNoise")
    stone_noise.inputs["Scale"].default_value = 0.05
    stone_noise.inputs["Detail"].default_value = 5.0
    nt.links.new(tex_coord.outputs["Object"], stone_noise.inputs["Vector"])

    stone_mix = nt.nodes.new("ShaderNodeMixRGB")
    stone_mix.inputs["Color1"].default_value = (0.44, 0.34, 0.26, 1.0)
    stone_mix.inputs["Color2"].default_value = (0.64, 0.52, 0.41, 1.0)
    nt.links.new(stone_noise.outputs["Fac"], stone_mix.inputs["Fac"])

    color_mix = nt.nodes.new("ShaderNodeMixRGB")
    color_mix.inputs["Color2"].default_value = (0.05, 0.09, 0.14, 1.0)  # deep reflective glass
    nt.links.new(glass_mask.outputs["Value"], color_mix.inputs["Fac"])
    nt.links.new(stone_mix.outputs["Color"], color_mix.inputs["Color1"])
    nt.links.new(color_mix.outputs["Color"], bsdf.inputs["Base Color"])

    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.clamp = True
    rough_map.inputs["From Min"].default_value = 0.0
    rough_map.inputs["From Max"].default_value = 1.0
    rough_map.inputs["To Min"].default_value = 0.74
    rough_map.inputs["To Max"].default_value = 0.06
    nt.links.new(glass_mask.outputs["Value"], rough_map.inputs["Value"])
    nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Recessed glass bump edge so pilasters cast crisp micro-shadows
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.18
    nt.links.new(inv_mortar.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # Warm varied apartment interior lighting (varies organically by Voronoi cell)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 0.12
    nt.links.new(tex_coord.outputs["Object"], vor.inputs["Vector"])

    lit_thresh = nt.nodes.new("ShaderNodeMapRange")
    lit_thresh.clamp = True
    lit_thresh.inputs["From Min"].default_value = 0.44
    lit_thresh.inputs["From Max"].default_value = 0.82
    lit_thresh.inputs["To Min"].default_value = 0.0
    lit_thresh.inputs["To Max"].default_value = emission_boost
    nt.links.new(vor.outputs["Distance"], lit_thresh.inputs["Value"])

    em_strength = nt.nodes.new("ShaderNodeMath")
    em_strength.operation = "MULTIPLY"
    em_strength.name = "ApartmentGlowMul"
    nt.links.new(glass_mask.outputs["Value"], em_strength.inputs[0])
    nt.links.new(lit_thresh.outputs["Result"], em_strength.inputs[1])

    bsdf.inputs["Emission"].default_value = (1.0, 0.72, 0.34, 1.0)
    nt.links.new(em_strength.outputs["Value"], bsdf.inputs["Emission Strength"])
    bsdf.inputs["Specular"].default_value = 0.85
    bsdf.inputs["Clearcoat"].default_value = 0.4
    return m


def _build_skyscraper_material(glow_strength=0.42):
    """Procedural glass-and-limestone downtown St. Louis skyline shader with
    crisp horizontal office window bands (masked by Brick grid — no Voronoi spots)."""
    m = bpy.data.materials.new(name="stl_skyline_mat")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tex_coord.outputs["Object"], sep.inputs["Vector"])

    # Horizontal office floor glazing bands every 3.8 m
    z_mod = nt.nodes.new("ShaderNodeMath")
    z_mod.operation = "MODULO"
    z_mod.inputs[1].default_value = 3.8
    nt.links.new(sep.outputs["Z"], z_mod.inputs[0])

    z_lo = nt.nodes.new("ShaderNodeMath")
    z_lo.operation = "GREATER_THAN"
    z_lo.inputs[1].default_value = 1.1
    nt.links.new(z_mod.outputs["Value"], z_lo.inputs[0])

    z_hi = nt.nodes.new("ShaderNodeMath")
    z_hi.operation = "LESS_THAN"
    z_hi.inputs[1].default_value = 3.0
    nt.links.new(z_mod.outputs["Value"], z_hi.inputs[0])

    win_band = nt.nodes.new("ShaderNodeMath")
    win_band.operation = "MULTIPLY"
    nt.links.new(z_lo.outputs["Value"], win_band.inputs[0])
    nt.links.new(z_hi.outputs["Value"], win_band.inputs[1])

    col_mix = nt.nodes.new("ShaderNodeMixRGB")
    col_mix.inputs["Color1"].default_value = (0.34, 0.34, 0.35, 1.0)  # architectural stone spandrel
    col_mix.inputs["Color2"].default_value = (0.10, 0.16, 0.24, 1.0)  # reflective curtain-wall glass
    nt.links.new(win_band.outputs["Value"], col_mix.inputs["Fac"])
    nt.links.new(col_mix.outputs["Color"], bsdf.inputs["Base Color"])

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 0.065
    nt.links.new(tex_coord.outputs["Object"], vor.inputs["Vector"])

    lit_cell = nt.nodes.new("ShaderNodeMapRange")
    lit_cell.clamp = True
    lit_cell.inputs["From Min"].default_value = 0.58
    lit_cell.inputs["From Max"].default_value = 0.85
    lit_cell.inputs["To Min"].default_value = 0.0
    lit_cell.inputs["To Max"].default_value = glow_strength
    nt.links.new(vor.outputs["Distance"], lit_cell.inputs["Value"])

    em_mask = nt.nodes.new("ShaderNodeMath")
    em_mask.operation = "MULTIPLY"
    nt.links.new(win_band.outputs["Value"], em_mask.inputs[0])
    nt.links.new(lit_cell.outputs["Result"], em_mask.inputs[1])

    bsdf.inputs["Metallic"].default_value = 0.45
    bsdf.inputs["Roughness"].default_value = 0.24
    bsdf.inputs["Emission"].default_value = (1.0, 0.78, 0.44, 1.0)
    nt.links.new(em_mask.outputs["Value"], bsdf.inputs["Emission Strength"])
    return m


def _build_floodplain_terrain_material():
    """Multi-scale Midwest river-valley landscape (woodlands, meadows, warm earth)."""
    m = bpy.data.materials.new(name="terrain_mat")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 0.0009
    nt.links.new(tex_coord.outputs["Object"], vor.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.0065
    noise.inputs["Detail"].default_value = 9.0
    noise.inputs["Roughness"].default_value = 0.68
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    mix_fac = nt.nodes.new("ShaderNodeMixRGB")
    mix_fac.inputs["Fac"].default_value = 0.55
    nt.links.new(vor.outputs["Color"], mix_fac.inputs["Color1"])
    nt.links.new(noise.outputs["Fac"], mix_fac.inputs["Color2"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elts = ramp.color_ramp.elements
    elts[0].position = 0.20
    elts[0].color = (0.032, 0.088, 0.028, 1.0)  # deep Mississippi woodland
    elts[1].position = 0.50
    elts[1].color = (0.075, 0.155, 0.052, 1.0)  # lush valley grass
    e2 = ramp.color_ramp.elements.new(0.75)
    e2.color = (0.145, 0.200, 0.072, 1.0)       # sunlit prairie olive
    e3 = ramp.color_ramp.elements.new(0.92)
    e3.color = (0.210, 0.185, 0.110, 1.0)       # golden harvest fields
    nt.links.new(mix_fac.outputs["Color"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.30
    bump.inputs["Distance"].default_value = 1.4
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.94
    return m


def _build_water_material(name, base_c, dark_c, macro_scale=0.03, micro_scale=0.32):
    """Multi-octave directional rippling water shader with SSR reflections."""
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = macro_scale
    n_macro.inputs["Detail"].default_value = 5.0
    n_macro.inputs["Roughness"].default_value = 0.55

    n_micro = nt.nodes.new("ShaderNodeTexNoise")
    n_micro.inputs["Scale"].default_value = micro_scale
    n_micro.inputs["Detail"].default_value = 8.0
    n_micro.inputs["Roughness"].default_value = 0.65

    nt.links.new(tex_coord.outputs["Object"], n_macro.inputs["Vector"])
    nt.links.new(tex_coord.outputs["Object"], n_micro.inputs["Vector"])

    col_mix = nt.nodes.new("ShaderNodeMixRGB")
    col_mix.inputs["Color1"].default_value = (*dark_c, 1.0)
    col_mix.inputs["Color2"].default_value = (*base_c, 1.0)
    nt.links.new(n_macro.outputs["Fac"], col_mix.inputs["Fac"])
    nt.links.new(col_mix.outputs["Color"], bsdf.inputs["Base Color"])

    h_mix = nt.nodes.new("ShaderNodeMath")
    h_mix.operation = "MULTIPLY_ADD"
    h_mix.inputs[1].default_value = 0.4
    nt.links.new(n_micro.outputs["Fac"], h_mix.inputs[0])
    nt.links.new(n_macro.outputs["Fac"], h_mix.inputs[2])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.085
    bump.inputs["Distance"].default_value = 0.15
    nt.links.new(h_mix.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Roughness"].default_value = 0.045
    bsdf.inputs["Specular"].default_value = 0.96
    bsdf.inputs["Clearcoat"].default_value = 1.0
    bsdf.inputs["Clearcoat Roughness"].default_value = 0.025
    return m


def build_materials(haze_rgb=(0.94, 0.72, 0.50), apartment_glow=0.85, enable_haze=True):
    """Create rich architectural & botanical PBR materials tuned for EEVEE."""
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
        nt, b, (0.72, 0.65, 0.55), (0.50, 0.44, 0.36),
        scale=0.018, roughness=0.72, bump_strength=0.08,
    )
    mats["ext_treads"] = m

    # 2. Sun-warmed limestone risers (fallback)
    m, nt, b = new_bsdf("ext_risers_mat")
    _add_noise_variation(
        nt, b, (0.50, 0.44, 0.36), (0.34, 0.29, 0.23),
        scale=0.03, roughness=0.72, bump_strength=0.09,
    )
    mats["ext_risers"] = m

    # 3. Parapet planter soil/hedge strips
    m, nt, b = new_bsdf("ext_planters_mat")
    _add_noise_variation(
        nt, b, (0.09, 0.26, 0.065), (0.035, 0.13, 0.028),
        scale=0.26, roughness=0.88, bump_strength=0.25,
    )
    mats["ext_planters"] = m
    mats["int_planters"] = m

    # 4. Three distinct stochastic botanical foliage species + woody bark trunks
    m, nt, b = new_bsdf("foliage_deep_mat")
    _add_noise_variation(
        nt, b, (0.055, 0.185, 0.045), (0.018, 0.085, 0.020),
        scale=0.35, roughness=0.86, bump_strength=0.34,
    )
    b.inputs["Subsurface"].default_value = 0.08
    b.inputs["Subsurface Color"].default_value = (0.15, 0.38, 0.06, 1.0)
    mats["foliage_deep"] = m

    m, nt, b = new_bsdf("foliage_lush_mat")
    _add_noise_variation(
        nt, b, (0.14, 0.32, 0.075), (0.06, 0.18, 0.035),
        scale=0.35, roughness=0.84, bump_strength=0.34,
    )
    b.inputs["Subsurface"].default_value = 0.12
    b.inputs["Subsurface Color"].default_value = (0.28, 0.48, 0.09, 1.0)
    mats["foliage_lush"] = m

    m, nt, b = new_bsdf("foliage_gold_mat")
    _add_noise_variation(
        nt, b, (0.48, 0.30, 0.07), (0.28, 0.15, 0.035),
        scale=0.35, roughness=0.82, bump_strength=0.32,
    )
    b.inputs["Subsurface"].default_value = 0.12
    b.inputs["Subsurface Color"].default_value = (0.72, 0.42, 0.08, 1.0)
    mats["foliage_gold"] = m

    m, nt, b = new_bsdf("tree_trunks_mat")
    _add_noise_variation(
        nt, b, (0.19, 0.12, 0.075), (0.09, 0.055, 0.035),
        scale=0.8, roughness=0.90, bump_strength=0.28,
    )
    mats["tree_trunks"] = m

    # Riverfront foliage copies (attach aerial haze to distant valley forests)
    for k_src, k_dst in (
        ("foliage_deep", "riverfront_foliage_deep"),
        ("foliage_lush", "riverfront_foliage_lush"),
        ("foliage_gold", "riverfront_foliage_gold"),
        ("tree_trunks", "riverfront_trunks"),
    ):
        dup = mats[k_src].copy()
        dup.name = f"{k_dst}_mat"
        mats[k_dst] = dup

    # 5. Personalized terrace cedar pergolas & varied patio fabric awnings
    m, nt, b = new_bsdf("terrace_pergolas_mat")
    _add_noise_variation(
        nt, b, (0.34, 0.19, 0.095), (0.20, 0.10, 0.05),
        scale=0.45, roughness=0.72, bump_strength=0.14,
    )
    mats["terrace_pergolas"] = m

    # Stochastic multi-color patio awnings (cream linen, terracotta, sage) via Voronoi
    m, nt, b = new_bsdf("terrace_awnings_mat")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 0.045
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elts = ramp.color_ramp.elements
    elts[0].position = 0.25
    elts[0].color = (0.86, 0.80, 0.68, 1.0)  # sunlit cream linen
    elts[1].position = 0.58
    elts[1].color = (0.68, 0.26, 0.16, 1.0)  # warm terracotta canvas
    e2 = ramp.color_ramp.elements.new(0.85)
    e2.color = (0.28, 0.42, 0.36, 1.0)       # muted sage architectural shade
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    mats["terrace_awnings"] = m

    # 6. Interior terraced civic bowl
    m, nt, b = new_bsdf("int_treads_mat")
    _add_noise_variation(
        nt, b, (0.68, 0.64, 0.56), (0.48, 0.45, 0.38),
        scale=0.022, roughness=0.72, bump_strength=0.06,
    )
    mats["int_treads"] = m

    m, nt, b = new_bsdf("int_risers_mat")
    _add_noise_variation(
        nt, b, (0.42, 0.42, 0.37), (0.26, 0.28, 0.25),
        scale=0.035, roughness=0.70, bump_strength=0.09,
    )
    mats["int_risers"] = m

    # 7. Central floor park meadow
    m, nt, b = new_bsdf("central_floor_mat")
    _add_noise_variation(
        nt, b, (0.11, 0.30, 0.09), (0.05, 0.18, 0.045),
        scale=0.035, roughness=0.90, bump_strength=0.18,
    )
    mats["central_floor"] = m

    # 8. Multi-octave rippling water (central lagoon & Mississippi River)
    mats["central_water"] = _build_water_material(
        "central_water_mat", (0.02, 0.11, 0.18), (0.01, 0.055, 0.10),
        macro_scale=0.12, micro_scale=0.55,
    )
    mats["river"] = _build_water_material(
        "river_mat", (0.022, 0.075, 0.125), (0.01, 0.042, 0.078),
        macro_scale=0.028, micro_scale=0.22,
    )

    # 9. Civic pavilion (warm travertine + subtle evening golden architectural glow)
    m, nt, b = new_bsdf("civic_pavilion_mat")
    _add_noise_variation(
        nt, b, (0.80, 0.70, 0.54), (0.60, 0.50, 0.38),
        scale=0.05, roughness=0.42, bump_strength=0.05,
    )
    b.inputs["Emission"].default_value = (1.0, 0.78, 0.45, 1.0)
    b.inputs["Emission Strength"].default_value = 0.08 if apartment_glow < 1.2 else 0.45
    mats["civic_pavilion"] = m

    # 10. Terraced residential bays (architectural glazing + warm limestone mullions)
    mats["residential_massing"] = _build_apartment_facade_material(
        emission_boost=apartment_glow
    )

    # 11. Switchback ramp promenade (warm architectural coral-terracotta stone)
    m, nt, b = new_bsdf("ramp_ribbon_mat")
    _add_noise_variation(
        nt, b, (0.74, 0.25, 0.15), (0.54, 0.17, 0.10),
        scale=0.08, roughness=0.62, bump_strength=0.07,
    )
    mats["ramp_ribbon"] = m

    # 12. Geodesic dome struts (brushed champagne-titanium alloy)
    m, nt, b = new_bsdf("dome_frame_mat")
    b.inputs["Base Color"].default_value = (0.88, 0.84, 0.76, 1.0)
    b.inputs["Metallic"].default_value = 0.80
    b.inputs["Roughness"].default_value = 0.22
    if apartment_glow > 1.2:
        # Subtle warm architectural uplighting on geodesic ribs at twilight (preserves rib detail)
        b.inputs["Emission"].default_value = (1.0, 0.76, 0.44, 1.0)
        b.inputs["Emission Strength"].default_value = 0.11
    mats["dome_frame"] = m

    # 13. Geodesic translucent ETFE sky-umbrella glazing (EEVEE alpha-blended, shadowless)
    m, nt, b = new_bsdf("dome_glazing_mat")
    m.blend_method = "BLEND"
    m.shadow_method = "NONE"
    m.show_transparent_back = False
    b.inputs["Base Color"].default_value = (0.76, 0.90, 1.0, 1.0)
    b.inputs["Specular"].default_value = 0.98
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["Clearcoat"].default_value = 1.0
    b.inputs["Clearcoat Roughness"].default_value = 0.03

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.30
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.clamp = True
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = 0.06
    mr.inputs["To Max"].default_value = 0.28
    nt.links.new(lw.outputs["Facing"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], b.inputs["Alpha"])
    mats["dome_glazing"] = m

    # 14. Alluvial floodplain, transit roads, Gateway Arch, and St. Louis skyline
    mats["terrain"] = _build_floodplain_terrain_material()

    m, nt, b = new_bsdf("transit_roads_mat")
    _add_noise_variation(
        nt, b, (0.22, 0.22, 0.24), (0.14, 0.14, 0.16),
        scale=0.05, roughness=0.78, bump_strength=0.06,
    )
    mats["transit_roads"] = m

    m, nt, b = new_bsdf("gateway_arch_mat")
    b.inputs["Base Color"].default_value = (0.94, 0.95, 0.97, 1.0)
    b.inputs["Metallic"].default_value = 0.92
    b.inputs["Roughness"].default_value = 0.14
    mats["gateway_arch"] = m

    mats["stl_skyline"] = _build_skyscraper_material(
        glow_strength=1.15 if apartment_glow > 1.2 else 0.32
    )

    # Attach smooth camera-distance atmospheric aerial perspective to valley context
    if enable_haze:
        for k in (
            "terrain", "river", "transit_roads", "gateway_arch", "stl_skyline",
            "riverfront_foliage_deep", "riverfront_foliage_lush",
            "riverfront_foliage_gold", "riverfront_trunks",
        ):
            _attach_atmospheric_haze(
                mats[k], haze_rgb=haze_rgb, start_m=1750.0, end_m=9500.0, max_haze=0.66
            )

    return mats


def setup_world_lighting(
    sun_elevation_deg=12.5,
    sun_azimuth_deg=-28.0,
    sun_energy=5.4,
    fill_energy=0.52,
    sky_strength=0.82,
    mode="golden_hour",
):
    """Set up dramatic golden-hour, twilight blue-hour, or clean studio lighting."""
    for obj in list(bpy.data.objects):
        if obj.type == "LIGHT":
            bpy.data.objects.remove(obj, do_unlink=True)

    # 1. Primary directional SUN lamp with 4.5 km shadow cascades + crisp contact shadows
    sun_data = bpy.data.lights.new(name="PrimarySun", type="SUN")
    sun_data.energy = sun_energy
    if mode == "studio":
        sun_data.color = (1.0, 0.97, 0.93)
    elif mode == "twilight":
        sun_data.color = (1.0, 0.56, 0.28)
    else:
        sun_data.color = (1.0, 0.78, 0.50)

    sun_data.angle = math.radians(1.2)
    sun_data.use_shadow = True
    sun_data.shadow_cascade_count = 4
    sun_data.shadow_cascade_max_distance = 4500.0
    sun_data.shadow_cascade_fade = 0.14
    sun_data.shadow_cascade_exponent = 0.82
    sun_data.shadow_buffer_bias = 0.12
    sun_data.use_contact_shadow = True
    sun_data.contact_shadow_distance = 4.5
    sun_data.contact_shadow_thickness = 0.55

    sun_obj = bpy.data.objects.new(name="PrimarySun", object_data=sun_data)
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

    # 2. Cool sky-fill bounce light (opposite azimuth, creates true warm-vs-cool chiaroscuro)
    fill_data = bpy.data.lights.new(name="SkyFill", type="SUN")
    fill_data.energy = fill_energy
    if mode == "studio":
        fill_data.color = (0.82, 0.88, 1.0)
    elif mode == "twilight":
        fill_data.color = (0.22, 0.40, 0.82)
    else:
        fill_data.color = (0.36, 0.60, 1.0)
    fill_data.use_shadow = False
    fill_obj = bpy.data.objects.new(name="SkyFill", object_data=fill_data)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = (
        math.radians(44.0),
        0.0,
        math.radians((sun_azimuth_deg + 165.0) % 360.0),
    )

    # 3. Warm crater interior civic glow light for amphitheater & twilight warmth
    if mode == "twilight":
        core_data = bpy.data.lights.new(name="CraterWarmGlow", type="POINT")
        core_data.energy = 2.0e6
        core_data.color = (1.0, 0.70, 0.34)
        core_data.shadow_soft_size = 110.0
        core_data.use_shadow = False
        core_obj = bpy.data.objects.new(name="CraterWarmGlow", object_data=core_data)
        bpy.context.collection.objects.link(core_obj)
        core_obj.location = (0.0, 0.0, 75.0)

    # 4. Procedural horizon-to-zenith sky dome with sunset cirrus clouds & solar halo
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("ArchitecturalWorld")
        bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")

    if mode == "studio":
        bg.inputs["Color"].default_value = (0.93, 0.94, 0.96, 1.0)
        bg.inputs["Strength"].default_value = 0.88
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
        return

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.clamp = True
    map_r.inputs["From Min"].default_value = -0.01
    map_r.inputs["From Max"].default_value = 0.24

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elts = ramp.color_ramp.elements
    if mode == "twilight":
        elts[0].position = 0.00
        elts[0].color = (0.85, 0.36, 0.16, 1.0)  # deep ember sunset horizon
        elts[1].position = 0.22
        elts[1].color = (0.42, 0.24, 0.38, 1.0)  # dusk violet-magenta band
        e2 = ramp.color_ramp.elements.new(0.55)
        e2.color = (0.09, 0.16, 0.36, 1.0)       # twilight cobalt
        e3 = ramp.color_ramp.elements.new(1.00)
        e3.color = (0.03, 0.06, 0.16, 1.0)       # deep blue-hour zenith
        cloud_col = (0.95, 0.48, 0.26, 1.0)
    else:
        elts[0].position = 0.00
        elts[0].color = (0.98, 0.58, 0.28, 1.0)  # rich amber-gold horizon
        elts[1].position = 0.26
        elts[1].color = (0.90, 0.68, 0.54, 1.0)  # sunlit coral-apricot mist
        e2 = ramp.color_ramp.elements.new(0.58)
        e2.color = (0.26, 0.48, 0.80, 1.0)       # crisp Midwest sky blue
        e3 = ramp.color_ramp.elements.new(1.00)
        e3.color = (0.08, 0.20, 0.48, 1.0)       # deep zenith sapphire
        cloud_col = (1.0, 0.80, 0.56, 1.0)

    # Wispy high-altitude cirrus clouds
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.5, 1.5, 11.0)
    clouds = nt.nodes.new("ShaderNodeTexNoise")
    clouds.inputs["Scale"].default_value = 4.6
    clouds.inputs["Detail"].default_value = 7.0
    clouds.inputs["Roughness"].default_value = 0.62

    cloud_mask = nt.nodes.new("ShaderNodeMapRange")
    cloud_mask.clamp = True
    cloud_mask.inputs["From Min"].default_value = 0.54
    cloud_mask.inputs["From Max"].default_value = 0.76
    cloud_mask.inputs["To Min"].default_value = 0.0
    cloud_mask.inputs["To Max"].default_value = 0.46

    alt_fade = nt.nodes.new("ShaderNodeMapRange")
    alt_fade.clamp = True
    alt_fade.inputs["From Min"].default_value = 0.02
    alt_fade.inputs["From Max"].default_value = 0.14

    cloud_fac = nt.nodes.new("ShaderNodeMath")
    cloud_fac.operation = "MULTIPLY"

    mix_clouds = nt.nodes.new("ShaderNodeMixRGB")
    mix_clouds.inputs["Color2"].default_value = cloud_col

    # Directional solar aura aligned with sun_dir
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (sun_dir.x, sun_dir.y, sun_dir.z)

    sun_map = nt.nodes.new("ShaderNodeMapRange")
    sun_map.clamp = True
    sun_map.inputs["From Min"].default_value = 0.68
    sun_map.inputs["From Max"].default_value = 0.998
    sun_map.inputs["To Min"].default_value = 0.0
    sun_map.inputs["To Max"].default_value = 0.75

    sun_pow = nt.nodes.new("ShaderNodeMath")
    sun_pow.operation = "POWER"
    sun_pow.inputs[1].default_value = 2.8

    mix_sun = nt.nodes.new("ShaderNodeMixRGB")
    mix_sun.blend_type = "ADD"
    mix_sun.inputs["Color2"].default_value = (1.0, 0.76, 0.42, 1.0)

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


def setup_eevee(samples=64, res=(1920, 1080), use_bloom=True, bloom_intensity=0.095):
    """Configure high-detail architectural EEVEE settings."""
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
    ee.gtao_distance = 16.0
    ee.gtao_factor = 1.65
    ee.gtao_quality = 0.80
    ee.use_gtao_bent_normals = True
    ee.use_gtao_bounce = True

    ee.use_ssr = True
    ee.use_ssr_refraction = True
    ee.ssr_quality = 0.80
    ee.ssr_thickness = 2.0
    ee.ssr_max_roughness = 0.45

    ee.use_bloom = use_bloom
    ee.bloom_threshold = 0.80
    ee.bloom_knee = 0.60
    ee.bloom_radius = 6.8
    ee.bloom_color = (1.0, 0.90, 0.72)
    ee.bloom_intensity = bloom_intensity


def load_meshes_to_blender(named_meshes, mats):
    """Create Blender mesh objects directly from surrogate Mesh objects."""
    objs = {}
    smooth_layers = {
        "dome_glazing", "terrain", "river", "central_water", "gateway_arch",
        "foliage_deep", "foliage_lush", "foliage_gold",
        "riverfront_foliage_deep", "riverfront_foliage_lush", "riverfront_foliage_gold",
    }
    for name, mesh in named_meshes.items():
        if not mesh.vertices or not mesh.faces:
            continue
        me = bpy.data.meshes.new(name)
        me.from_pydata(mesh.vertices, [], mesh.faces)
        me.update()
        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)
        use_smooth = name in smooth_layers
        for poly in me.polygons:
            poly.use_smooth = use_smooth
        if name in mats:
            obj.data.materials.append(mats[name])
        objs[name] = obj
    return objs


def assign_materials(objs, mats):
    """Swap materials cleanly between lighting moods (e.g. golden hour vs twilight)."""
    for name, obj in objs.items():
        if name in mats:
            obj.data.materials.clear()
            obj.data.materials.append(mats[name])


def add_camera(name, location, look_at=None, lens=35.0, ortho=False,
               ortho_scale=None, rotation_euler=None):
    cam_data = bpy.data.cameras.new(name)
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = location
    cam_data.clip_start = 0.4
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


def polish_render(
    png_path,
    grade="golden",
    contrast=1.12,
    saturation=1.14,
    optical_bloom=0.20,
    vignette=0.14,
):
    """Dual-radius photographic bloom, split-tone filmic grade, clarity & subtle vignette."""
    img = Image.open(png_path).convert("RGB")
    arr = np.asarray(img, dtype=np.float32) / 255.0
    mean_lum = float(arr.mean())
    if mean_lum < 0.015:
        raise RuntimeError(f"Rendered frame {png_path} is nearly black (mean={mean_lum:.4f})")

    if grade != "none":
        # 1. Dual-radius optical halation/bloom on specular highlights & glowing windows
        if optical_bloom > 0.0:
            lum = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
            hi_mask = np.clip((lum - 0.68) / 0.32, 0.0, 1.0)[..., None]
            hi_rgb = arr * hi_mask
            hi_u8 = np.clip(hi_rgb * 255.0, 0, 255).astype(np.uint8)
            hi_img = Image.fromarray(hi_u8)
            tight = np.asarray(hi_img.filter(ImageFilter.GaussianBlur(radius=6)), dtype=np.float32) / 255.0
            wide = np.asarray(hi_img.filter(ImageFilter.GaussianBlur(radius=24)), dtype=np.float32) / 255.0
            warm_tint = np.array([1.06, 0.98, 0.86], dtype=np.float32)
            arr = arr + (0.65 * tight + 0.45 * wide) * warm_tint * optical_bloom

        # 2. Architectural split-toning (cool azure shadows, warm sunlit highlights)
        lum = (0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2])[..., None]
        if grade == "twilight":
            shadow_tint = np.array([0.88, 0.94, 1.12], dtype=np.float32)
            hi_tint = np.array([1.10, 0.98, 0.86], dtype=np.float32)
        else:
            shadow_tint = np.array([0.92, 0.96, 1.06], dtype=np.float32)
            hi_tint = np.array([1.06, 1.00, 0.92], dtype=np.float32)
        tone = shadow_tint * (1.0 - lum) + hi_tint * lum
        arr = np.clip(arr * tone, 0.0, 1.0)

        # 3. Gentle photographic S-curve for shadow depth & highlight roll-off
        arr = np.clip(arr + 0.045 * np.sin(math.pi * arr) * (arr - 0.48), 0.0, 1.0)

        # 4. Subtle architectural lens vignette (focuses eye on the megastructure)
        if vignette > 0.0:
            h, w, _ = arr.shape
            yy, xx = np.ogrid[:h, :w]
            nx = (xx - 0.5 * w) / (0.5 * w)
            ny = (yy - 0.5 * h) / (0.5 * h)
            r2 = nx * nx + ny * ny
            vig = np.clip(1.0 - vignette * np.maximum(0.0, r2 - 0.35), 0.72, 1.0)[..., None]
            arr = arr * vig

        img = Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8))

    if contrast != 1.0:
        img = ImageEnhance.Contrast(img).enhance(contrast)
    if saturation != 1.0:
        img = ImageEnhance.Color(img).enhance(saturation)
    img = img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=55, threshold=2))
    img.save(png_path, optimize=True)
    return mean_lum


def render_view(
    out_path,
    cam,
    samples=64,
    res=(1920, 1080),
    use_bloom=True,
    bloom_intensity=0.095,
    grade="golden",
    contrast=1.12,
    saturation=1.14,
    optical_bloom=0.20,
    vignette=0.14,
):
    setup_eevee(
        samples=samples, res=res, use_bloom=use_bloom, bloom_intensity=bloom_intensity
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    lum = polish_render(
        out_path,
        grade=grade,
        contrast=contrast,
        saturation=saturation,
        optical_bloom=optical_bloom,
        vignette=vignette,
    )
    print(f"RENDERED: {out_path} (mean_lum={lum:.3f})")


def main(argv=None):
    args = list(sys.argv if argv is None else argv)
    user_args = args[args.index("--") + 1:] if "--" in args else []
    only_views = None
    filtered_args = []
    i = 0
    while i < len(user_args):
        if user_args[i] == "--views" and i + 1 < len(user_args):
            only_views = {v.strip() for v in user_args[i + 1].split(",") if v.strip()}
            i += 2
        else:
            filtered_args.append(user_args[i])
            i += 1
    out_dir = (
        filtered_args[0]
        if filtered_args
        else os.path.join(preset_mod.OUTPUT_DIR, "renders")
    )
    os.makedirs(out_dir, exist_ok=True)

    def _want(key):
        return only_views is None or key in only_views

    preset = arch.get_architectural_preset()
    print("Building high-res 50x50 architectural surrogate with stochastic vegetation (ring_n=256)...")
    named_meshes, path_pts, report = arch.build_architectural_surrogate(
        preset, ring_n=256, include_dome=True, include_context=True, include_vegetation=True
    )
    vs = report["vegetation_stats"]
    print(
        f"Built {report['total_faces']:,} faces across {len(named_meshes)} layers "
        f"(ext_trees={vs['exterior_trees']}, int_trees={vs['interior_trees']}, "
        f"park_trees={vs['park_trees']}, riverfront={vs['riverfront_trees']}, "
        f"pergolas={vs['pergolas']}, awnings={vs['awnings']})."
    )

    # Keep CAD OBJ cleanly scoped to architectural shell + terraces + dome (skip huge terrain/forest)
    cad_exclude = {
        "terrain", "river", "transit_roads", "gateway_arch", "stl_skyline",
        "riverfront_foliage_deep", "riverfront_foliage_lush",
        "riverfront_foliage_gold", "riverfront_trunks",
        "foliage_deep", "foliage_lush", "foliage_gold", "tree_trunks",
    }
    cad_layers = {k: v for k, v in named_meshes.items() if k not in cad_exclude}
    arch_obj = os.path.join(os.path.dirname(out_dir), "fuller_architectural_50x50.obj")
    export.write_obj(cad_layers, arch_obj)
    print(f"Exported architectural OBJ: {arch_obj}")

    clear_scene()
    mats_golden = build_materials(
        haze_rgb=(0.94, 0.70, 0.48), apartment_glow=0.85, enable_haze=True
    )
    objs = load_meshes_to_blender(named_meshes, mats_golden)

    # Hide plain ext_risers when residential_massing provides the inhabited glazing facade
    if "ext_risers" in objs and "residential_massing" in objs:
        objs["ext_risers"].hide_render = True

    # ── HERO 1: Golden-Hour Aerial Hero View (Crater + Dome + Stochastic Trees + Arch + Skyline) ──
    if _want("hero_01"):
        setup_world_lighting(
            sun_elevation_deg=12.5, sun_azimuth_deg=-28.0,
            sun_energy=5.6, fill_energy=0.48, sky_strength=0.82, mode="golden_hour",
        )
        cam_hero1 = add_camera(
            "Hero1GoldenAerial",
            location=(1340.0, -1210.0, 385.0),
            look_at=(-270.0, 110.0, 86.0),
            lens=31.0,
        )
        render_view(
            os.path.join(out_dir, "hero_01_golden_hour_aerial.png"),
            cam_hero1, samples=64, res=(1920, 1080),
            use_bloom=True, bloom_intensity=0.10, grade="golden",
            contrast=1.12, saturation=1.14, optical_bloom=0.22, vignette=0.14,
        )

    # ── HERO 2: Interior Crater Amphitheater & Hanging Gardens under Geodesic Canopy ──
    if _want("hero_02"):
        setup_world_lighting(
            sun_elevation_deg=21.0, sun_azimuth_deg=-42.0,
            sun_energy=5.2, fill_energy=0.55, sky_strength=0.90, mode="golden_hour",
        )
        cam_hero2 = add_camera(
            "Hero2CraterInterior",
            location=(235.0, -225.0, 142.0),
            look_at=(-115.0, 95.0, 58.0),
            lens=20.0,
        )
        render_view(
            os.path.join(out_dir, "hero_02_crater_amphitheater.png"),
            cam_hero2, samples=64, res=(1920, 1080),
            use_bloom=True, bloom_intensity=0.095, grade="golden",
            contrast=1.12, saturation=1.14, optical_bloom=0.18, vignette=0.12,
        )

    # ── HERO 3: Architectural Terrace Promenade (Lived-In Trees, Pergolas, Glazing & Ramp) ──
    ribbon_verts = named_meshes["ramp_ribbon"].vertices
    pts = extract_ribbon_centerline(ribbon_verts)
    p0 = pts[8]
    p1 = pts[92]
    r0 = math.hypot(p0[0], p0[1])
    ux, uy = p0[0] / max(r0, 1e-6), p0[1] / max(r0, 1e-6)
    tx, ty = -uy, ux
    cam_hero3 = add_camera(
        "Hero3Promenade",
        location=(p0[0] + ux * 46.0 - tx * 34.0, p0[1] + uy * 46.0 - ty * 34.0, p0[2] + 30.0),
        look_at=(p1[0] - tx * 14.0, p1[1] - ty * 14.0, p1[2] + 10.0),
        lens=26.0,
    )
    if _want("hero_03"):
        setup_world_lighting(
            sun_elevation_deg=15.0, sun_azimuth_deg=122.0,
            sun_energy=5.0, fill_energy=0.52, sky_strength=0.86, mode="golden_hour",
        )
        render_view(
            os.path.join(out_dir, "hero_03_terrace_promenade.png"),
            cam_hero3, samples=64, res=(1920, 1080),
            use_bloom=True, bloom_intensity=0.085, grade="golden",
            contrast=1.11, saturation=1.13, optical_bloom=0.16, vignette=0.10,
        )

    # ── HERO 5: Blue-Hour / Twilight Dusk Illuminated Megacity ──
    if _want("hero_05"):
        mats_twilight = build_materials(
            haze_rgb=(0.30, 0.24, 0.36), apartment_glow=2.45, enable_haze=True
        )
        assign_materials(objs, mats_twilight)
        setup_world_lighting(
            sun_elevation_deg=5.0, sun_azimuth_deg=-34.0,
            sun_energy=1.65, fill_energy=0.32, sky_strength=0.55, mode="twilight",
        )
        cam_hero5 = add_camera(
            "Hero5TwilightAerial",
            location=(1260.0, -1180.0, 355.0),
            look_at=(-250.0, 100.0, 88.0),
            lens=31.0,
        )
        render_view(
            os.path.join(out_dir, "hero_05_twilight_dusk_aerial.png"),
            cam_hero5, samples=64, res=(1920, 1080),
            use_bloom=True, bloom_intensity=0.11, grade="twilight",
            contrast=1.14, saturation=1.16, optical_bloom=0.22, vignette=0.16,
        )
        assign_materials(objs, mats_golden)

    # ── HERO 4: Open Crater Architectural Overview (Dome Hidden — Pure Geometry & Gardens) ──
    for k in ("dome_frame", "dome_glazing"):
        if k in objs:
            objs[k].hide_render = True
    if _want("hero_04"):
        setup_world_lighting(
            sun_elevation_deg=22.0, sun_azimuth_deg=-34.0,
            sun_energy=5.2, fill_energy=0.52, sky_strength=0.86, mode="golden_hour",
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
            use_bloom=True, bloom_intensity=0.06, grade="golden",
            contrast=1.10, saturation=1.13, optical_bloom=0.12, vignette=0.10,
        )

    # ── REFRESH DIAGNOSTIC RENDERS (Clean, Z-Fight-Free, High-Res) ──
    for k in (
        "terrain", "river", "transit_roads", "gateway_arch", "stl_skyline",
        "riverfront_foliage_deep", "riverfront_foliage_lush",
        "riverfront_foliage_gold", "riverfront_trunks",
    ):
        if k in objs:
            objs[k].hide_render = True
    if _want("01_top_plan"):
        setup_world_lighting(
            sun_elevation_deg=48.0, sun_azimuth_deg=-35.0,
            sun_energy=3.8, fill_energy=0.95, sky_strength=0.90, mode="studio",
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
            use_bloom=False, grade="none", contrast=1.06, saturation=1.06,
            optical_bloom=0.0, vignette=0.0,
        )

    if _want("06_ramp_flythrough"):
        setup_world_lighting(
            sun_elevation_deg=18.0, sun_azimuth_deg=122.0,
            sun_energy=4.8, fill_energy=0.55, sky_strength=0.88, mode="golden_hour",
        )
        render_view(
            os.path.join(out_dir, "06_ramp_flythrough.png"),
            cam_hero3, samples=48, res=(1600, 1200),
            use_bloom=True, bloom_intensity=0.06, grade="golden",
            contrast=1.08, saturation=1.10, optical_bloom=0.10, vignette=0.06,
        )

    print("PICTURESQUE_GALLERY_OK", out_dir)


if __name__ == "__main__":
    main()
