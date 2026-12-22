"""Surrogate for build_terrace_domain / build_central_floor: explicit
quad-strip meshes between sampled rings instead of Brep.CreateFromLoft
/ Brep.CreatePlanarBreps.
"""

from . import geometry as geo
from .mesh import Mesh, fan_disc, ring_strip


def iter_terrace_levels(level_radii, z_low, z_high, terrace_tread_depth, shrinking=None):
    """Yield `(i, z, outer_r, inner_r)` for every level in a terrace domain.

    Shared by `build_terrace_domain`, `build_check_rings`, and
    `render_section_diagram.staircase` so all three stay geometrically
    consistent.
    """
    level_count = len(level_radii)
    if level_count < 2:
        raise ValueError("level_radii must contain at least 2 levels")
    if shrinking is None:
        shrinking = level_radii[0] > level_radii[-1]

    for i in range(level_count):
        t = float(i) / float(level_count - 1)
        z = z_low + t * (z_high - z_low)
        outer_r = level_radii[i]
        inner_r = (
            max(outer_r - terrace_tread_depth, 0.0)
            if shrinking
            else outer_r + terrace_tread_depth
        )
        yield i, z, outer_r, inner_r


def build_terrace_domain(center_pt, level_radii, z_low, z_high,
                         terrace_tread_depth, field,
                         skip_first_tread=False, skip_last_tread=False,
                         ring_n=96):
    level_count = len(level_radii)
    tread_meshes = []
    riser_meshes = []
    rings = []  # (outer_pts, outer_r, z, inner_pts, inner_r) -- matches v8

    for _, z, outer_r, inner_r in iter_terrace_levels(
        level_radii, z_low, z_high, terrace_tread_depth
    ):
        outer_pts = geo.ring_points(center_pt, outer_r, z, field, ring_n)
        inner_pts = geo.ring_points(center_pt, inner_r, z, field, ring_n)
        rings.append((outer_pts, outer_r, z, inner_pts, inner_r))

    for i, (outer_pts, _, _, inner_pts, _) in enumerate(rings):
        is_first = (i == 0)
        is_last = (i == level_count - 1)
        draw_tread = not ((is_first and skip_first_tread) or (is_last and skip_last_tread))

        if draw_tread:
            tread_meshes.append(ring_strip(outer_pts, inner_pts))

        if i < level_count - 1:
            outer_next_pts = rings[i + 1][0]
            riser_meshes.append(ring_strip(inner_pts, outer_next_pts))

    return tread_meshes, riser_meshes, rings


def build_check_rings(center_pt, level_radii, z_low, z_high,
                      terrace_tread_depth, field):
    """Same (outer_pts, outer_r, z, inner_pts, inner_r) structure as
    build_terrace_domain's `rings` return, but at adaptive high
    resolution (geo.suggested_ring_n) so ray-cast containment checks
    in ramp.py aren't biased by chord sagitta -- NOT used for the
    visible mesh, which stays at the coarser default ring_n=96."""
    rings = []
    for _, z, outer_r, inner_r in iter_terrace_levels(
        level_radii, z_low, z_high, terrace_tread_depth
    ):
        outer_pts = geo.ring_points(center_pt, outer_r, z, field, geo.suggested_ring_n(outer_r))
        inner_pts = geo.ring_points(center_pt, inner_r, z, field, geo.suggested_ring_n(inner_r))
        rings.append((outer_pts, outer_r, z, inner_pts, inner_r))
    return rings


def build_central_floor(center_pt, central_floor_radius, z, field, ring_n=96):
    if central_floor_radius <= 0.0:
        return None
    ring_pts = geo.ring_points(center_pt, central_floor_radius, z, field, ring_n)
    floor_pt = (center_pt[0], center_pt[1], center_pt[2] + z)
    return fan_disc(floor_pt, ring_pts)


def combine(meshes):
    out = Mesh()
    for m in meshes:
        out.extend(m)
    return out
