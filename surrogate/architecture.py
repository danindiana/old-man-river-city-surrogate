"""Full architectural assembly for Buckminster Fuller's Old Man River's City.

Extends the diagnostic Option B surrogate (`FULLER_HYBRID_PRESET`) with:
  1. Independent interior terrace resolution (`FULLER_ARCHITECTURAL_PRESET`:
     50 exterior terraces AND 50 interior terraces, addressing the modeling
     limitation documented in `extracted/fullers_hybrid_option_b.py`).
  2. Enabled terraced residential massing (12 m deep family dwelling bays).
  3. Geodesic sky-umbrella dome (subdivided icosahedral spherical cap spanning
     the 1/2-mile crater rim, separated into space-frame struts + glazing).
  4. Vegetated terrace planter bands ("hanging gardens") and central park
     water-retention lagoon + civic pavilion at z=0.
  5. Surrounding East St. Louis / Mississippi River alluvial floodplain context
     with a true-scale Gateway Arch (192 m) silhouette across the river.
"""

import math
import random

from . import geometry as geo
from . import preset as preset_mod
from . import ramp as ramp_mod
from . import residential, terraces
from .mesh import Mesh, fan_disc, ring_strip

MILE_TO_M = 1609.344
FT_TO_M = 0.3048


def get_architectural_preset():
    """Return the full 50x50 Fuller architectural preset (independent interior
    tread depth + enabled 12m residential bays + geodesic dome parameters)."""
    p = dict(preset_mod.get_default_preset())
    p.update({
        "interior_level_count": 51,       # 50 interior vertical intervals (Fuller's spec)
        "interior_tread_depth": 5.0,      # fits 50 intervals across 402.3 -> 150.0 m (avg 5.05 m)
        "residential_depth": 12.0,        # 12 m (~39.4 ft) terraced dwelling depth
        "dome_rise_m": 76.2,              # 250 ft spherical-cap rise above 500 ft rim
        "dome_frequency": 10,             # 6 * 10^2 = 600 crisp geodesic panels
        "ramp_z_offset": 0.12,            # eliminates coplanar z-fighting on treads
    })
    return p


def _normalize3(v):
    length = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if length < 1e-12:
        return (0.0, 0.0, 1.0)
    return (v[0] / length, v[1] / length, v[2] / length)


def _icosahedron_tris():
    """Return unit-sphere vertices and 20 triangular faces of a regular icosahedron."""
    phi = (1.0 + math.sqrt(5.0)) / 2.0
    raw = [
        (-1, phi, 0), (1, phi, 0), (-1, -phi, 0), (1, -phi, 0),
        (0, -1, phi), (0, 1, phi), (0, -1, -phi), (0, 1, -phi),
        (phi, 0, -1), (phi, 0, 1), (-phi, 0, -1), (-phi, 0, 1),
    ]
    verts = [_normalize3(v) for v in raw]
    faces = [
        (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
        (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
        (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
        (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
    ]
    return verts, faces


def _subdivide_tri(v0, v1, v2, freq):
    """Subdivide spherical triangle into freq^2 triangles projected onto unit sphere."""
    grid = {}
    for i in range(freq + 1):
        for j in range(freq + 1 - i):
            k = freq - i - j
            x = (i * v0[0] + j * v1[0] + k * v2[0]) / freq
            y = (i * v0[1] + j * v1[1] + k * v2[1]) / freq
            z = (i * v0[2] + j * v1[2] + k * v2[2]) / freq
            grid[(i, j)] = _normalize3((x, y, z))

    tris = []
    for i in range(freq):
        for j in range(freq - i):
            a = grid[(i, j)]
            b = grid[(i + 1, j)]
            c = grid[(i, j + 1)]
            tris.append((a, b, c))
            if i + j + 1 < freq:
                d = grid[(i + 1, j + 1)]
                tris.append((b, d, c))
    return tris


def _add_strut(mesh, p0, p1, radius):
    """Add a 4-sided structural tube (octagonal/square prism) between p0 and p1."""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if length < 1e-6:
        return
    tx, ty, tz = dx / length, dy / length, dz / length
    # Pick stable reference axis for cross product
    ref = (0.0, 0.0, 1.0) if abs(tz) < 0.9 else (1.0, 0.0, 0.0)
    ux = ty * ref[2] - tz * ref[1]
    uy = tz * ref[0] - tx * ref[2]
    uz = tx * ref[1] - ty * ref[0]
    ux, uy, uz = _normalize3((ux, uy, uz))
    vx = ty * uz - tz * uy
    vy = tz * ux - tx * uz
    vz = tx * uy - ty * ux

    ring0 = []
    ring1 = []
    for a in range(4):
        ang = a * math.pi * 0.5 + math.pi * 0.25
        ca, sa = math.cos(ang) * radius, math.sin(ang) * radius
        ox = ux * ca + vx * sa
        oy = uy * ca + vy * sa
        oz = uz * ca + vz * sa
        ring0.append(mesh.add_vertex(p0[0] + ox, p0[1] + oy, p0[2] + oz))
        ring1.append(mesh.add_vertex(p1[0] + ox, p1[1] + oy, p1[2] + oz))

    for a in range(4):
        b = (a + 1) % 4
        mesh.add_quad(ring0[a], ring0[b], ring1[b], ring1[a])


def build_geodesic_dome(center_pt, rim_radius, rim_z, rise_m=76.2, frequency=10,
                        strut_radius=1.15, wobble_field=None):
    """Construct a dense Fuller-style triangulated geodesic spherical-cap dome
    spanning `rim_radius` at `rim_z`.

    Uses exact spherical-cap geometry:
        R_sphere = (rim_radius^2 + rise_m^2) / (2 * rise_m)
        z_center = rim_z + rise_m - R_sphere

    Subdivides `frequency` concentric geodesic latitude rings where ring `k`
    has `6 * k` vertices (6-fold Fuller dome symmetry, producing `6 * freq^2`
    nearly equilateral triangular panels across the entire cap — e.g. 600
    crisp panels at `frequency=10`), radially blended with `wobble_field` at the
    rim so it seats cleanly onto the crater rim esplanade.
    Returns `(dome_frame_mesh, dome_glazing_mesh, dome_metrics)`.
    """
    if rim_radius <= 0.0 or rise_m <= 0.0 or frequency < 1:
        raise ValueError("rim_radius, rise_m must be > 0 and frequency >= 1")

    cx, cy, cz = center_pt
    sphere_r = (rim_radius * rim_radius + rise_m * rise_m) / (2.0 * rise_m)
    sphere_cz = cz + rim_z + rise_m - sphere_r
    theta_max = math.asin(min(1.0, rim_radius / sphere_r))

    def cap_point(ring_idx, azim):
        frac = float(ring_idx) / float(frequency)
        theta = frac * theta_max
        r_xy = sphere_r * math.sin(theta)
        pz = sphere_cz + sphere_r * math.cos(theta)
        wf = 1.0
        if wobble_field is not None and ring_idx > 0:
            # Blend wobble smoothly from 0% at apex to 100% at the rim
            wf = 1.0 + (wobble_field.factor(azim) - 1.0) * (frac * frac)
        px = cx + r_xy * wf * math.cos(azim)
        py = cy + r_xy * wf * math.sin(azim)
        return (px, py, pz)

    # Build vertices by ring: ring 0 = [apex], ring k = 6*k evenly spaced points
    rings = [[cap_point(0, 0.0)]]
    for k in range(1, frequency + 1):
        n_k = 6 * k
        ring_pts = [cap_point(k, 2.0 * math.pi * i / n_k) for i in range(n_k)]
        rings.append(ring_pts)

    glazing = Mesh()
    frame = Mesh()
    seen_edges = set()
    total_strut_len = 0.0
    surface_area = 0.0

    def add_panel(pa, pb, pc):
        nonlocal surface_area, total_strut_len
        ab = (pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2])
        ac = (pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2])
        cr = (
            ab[1] * ac[2] - ab[2] * ac[1],
            ab[2] * ac[0] - ab[0] * ac[2],
            ab[0] * ac[1] - ab[1] * ac[0],
        )
        area = 0.5 * math.sqrt(cr[0] * cr[0] + cr[1] * cr[1] + cr[2] * cr[2])
        if area < 1e-3:
            return
        surface_area += area
        ia = glazing.add_vertex(*pa)
        ib = glazing.add_vertex(*pb)
        ic = glazing.add_vertex(*pc)
        glazing.add_tri(ia, ib, ic)

        for p_start, p_end in ((pa, pb), (pb, pc), (pc, pa)):
            k0 = (round(p_start[0], 1), round(p_start[1], 1), round(p_start[2], 1))
            k1 = (round(p_end[0], 1), round(p_end[1], 1), round(p_end[2], 1))
            ekey = (k0, k1) if k0 <= k1 else (k1, k0)
            if ekey in seen_edges:
                continue
            seen_edges.add(ekey)
            seg_len = math.dist(p_start, p_end)
            if seg_len > 0.5:
                total_strut_len += seg_len
                _add_strut(frame, p_start, p_end, strut_radius)

    # Ring 0 -> Ring 1: 6 triangles meeting at zenith
    apex = rings[0][0]
    r1 = rings[1]
    for s in range(6):
        add_panel(apex, r1[s], r1[(s + 1) % 6])

    # Ring k -> Ring k+1 across all 6 symmetric sectors
    for k in range(1, frequency):
        inner = rings[k]
        outer = rings[k + 1]
        n_in = 6 * k
        n_out = 6 * (k + 1)
        for sector in range(6):
            for j in range(k):
                i0 = (sector * k + j) % n_in
                i1 = (sector * k + j + 1) % n_in
                o0 = (sector * (k + 1) + j) % n_out
                o1 = (sector * (k + 1) + j + 1) % n_out
                o2 = (sector * (k + 1) + j + 2) % n_out
                add_panel(inner[i0], outer[o0], outer[o1])
                add_panel(inner[i0], outer[o1], inner[i1])
                if j == k - 1:
                    add_panel(inner[i1], outer[o1], outer[o2])

    # Heavy tension ring along the outer rim perimeter
    outer_rim = rings[frequency]
    for i in range(len(outer_rim)):
        p0 = outer_rim[i]
        p1 = outer_rim[(i + 1) % len(outer_rim)]
        _add_strut(frame, p0, p1, strut_radius * 1.8)
        total_strut_len += math.dist(p0, p1)

    analytic_area = 2.0 * math.pi * sphere_r * rise_m
    enclosed_vol = (math.pi * rise_m / 6.0) * (3.0 * rim_radius * rim_radius + rise_m * rise_m)

    metrics = {
        "sphere_radius_m": sphere_r,
        "rim_radius_m": rim_radius,
        "rise_m": rise_m,
        "apex_z_m": rim_z + rise_m,
        "mesh_surface_area_m2": surface_area,
        "analytic_surface_area_m2": analytic_area,
        "enclosed_cap_volume_m3": enclosed_vol,
        "strut_count": len(seen_edges) + len(outer_rim),
        "total_strut_length_m": total_strut_len,
    }
    return frame, glazing, metrics


def build_terrace_planters(rings, planter_width=1.4, planter_height=0.55,
                           center_pt=(0.0, 0.0, 0.0), inset_from_outer=0.25):
    """Build raised vegetated planter strips along the outer parapet of every terrace."""
    planters = Mesh()
    cx, cy, _ = center_pt
    for outer_pts, _, _, _, _ in rings:
        n = len(outer_pts)
        top_outer = []
        top_inner = []
        base_outer = []
        for x, y, z in outer_pts:
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy)
            if d < 1e-6:
                continue
            ux, uy = dx / d, dy / d
            r_out = max(d - inset_from_outer, 0.0)
            r_in = max(r_out - planter_width, 0.0)
            base_outer.append((cx + ux * r_out, cy + uy * r_out, z + 0.02))
            top_outer.append((cx + ux * r_out, cy + uy * r_out, z + planter_height))
            top_inner.append((cx + ux * r_in, cy + uy * r_in, z + planter_height))
        if len(top_outer) == n and n >= 3:
            planters.extend(ring_strip(top_outer, top_inner))
            planters.extend(ring_strip(base_outer, top_outer))
    return planters


# Precomputed unit icosahedron vertices & faces for fast, organic multi-lobe tree crowns
_PHI = 0.5 * (1.0 + math.sqrt(5.0))
_ICO_NORM = math.hypot(1.0, _PHI)
_ICO_VERTS = [
    (x / _ICO_NORM, y / _ICO_NORM, z / _ICO_NORM)
    for x, y, z in (
        (-1, _PHI, 0), (1, _PHI, 0), (-1, -_PHI, 0), (1, -_PHI, 0),
        (0, -1, _PHI), (0, 1, _PHI), (0, -1, -_PHI), (0, 1, -_PHI),
        (_PHI, 0, -1), (_PHI, 0, 1), (-_PHI, 0, -1), (-_PHI, 0, 1),
    )
]
_ICO_FACES = (
    (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
    (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
    (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
    (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
)


def _add_icosphere_puff(mesh, cx, cy, cz, rx, ry, rz, yaw=0.0):
    """Add an oriented, slightly squashed icosahedral foliage puff."""
    cyaw, syaw = math.cos(yaw), math.sin(yaw)
    base = []
    for vx, vy, vz in _ICO_VERTS:
        x0 = vx * rx
        y0 = vy * ry
        xr = x0 * cyaw - y0 * syaw
        yr = x0 * syaw + y0 * cyaw
        base.append(mesh.add_vertex(cx + xr, cy + yr, cz + vz * rz))
    for a, b, c in _ICO_FACES:
        mesh.add_tri(base[a], base[b], base[c])


def _add_organic_tree(foliage_mesh, trunks_mesh, cx, cy, cz, radius=2.6, height=4.4,
                      rng=None, lobes=3):
    """Add a realistic multi-lobe broadleaf tree crown + tapered woody trunk."""
    if rng is None:
        rng = random.Random(0)
    trunk_r_bot = max(0.10, radius * 0.13)
    trunk_r_top = trunk_r_bot * 0.55
    trunk_h = height * rng.uniform(0.32, 0.44)
    yaw = rng.uniform(0.0, 2.0 * math.pi)

    # 5-sided tapered woody trunk
    n_t = 5
    b_ring, t_ring = [], []
    for i in range(n_t):
        a = yaw + 2.0 * math.pi * i / n_t
        ca, sa = math.cos(a), math.sin(a)
        b_ring.append(trunks_mesh.add_vertex(cx + trunk_r_bot * ca, cy + trunk_r_bot * sa, cz))
        t_ring.append(
            trunks_mesh.add_vertex(cx + trunk_r_top * ca, cy + trunk_r_top * sa, cz + trunk_h)
        )
    for i in range(n_t):
        j = (i + 1) % n_t
        trunks_mesh.add_quad(b_ring[i], b_ring[j], t_ring[j], t_ring[i])

    # Primary central crown puff
    crown_z = cz + trunk_h + height * 0.34
    _add_icosphere_puff(
        foliage_mesh, cx, cy, crown_z,
        radius * rng.uniform(0.88, 1.05),
        radius * rng.uniform(0.85, 1.02),
        height * rng.uniform(0.28, 0.36),
        yaw=yaw,
    )
    # Overlapping asymmetric secondary foliage lobes for natural organic silhouette
    for k in range(max(0, lobes - 1)):
        la = yaw + (2.0 * math.pi * k / max(1, lobes - 1)) + rng.uniform(-0.45, 0.45)
        off_r = radius * rng.uniform(0.32, 0.52)
        off_z = height * rng.uniform(-0.10, 0.14)
        l_rad = radius * rng.uniform(0.55, 0.78)
        _add_icosphere_puff(
            foliage_mesh,
            cx + off_r * math.cos(la),
            cy + off_r * math.sin(la),
            crown_z + off_z,
            l_rad,
            l_rad * rng.uniform(0.85, 1.12),
            l_rad * rng.uniform(0.72, 0.96),
            yaw=la,
        )


def _add_oriented_box(mesh, cx, cy, z0, length_t, width_r, height_z, ux, uy):
    """Add a box aligned with radial unit vector (ux, uy) and tangent (-uy, ux)."""
    tx, ty = -uy, ux
    hl, hw = 0.5 * length_t, 0.5 * width_r
    corners = (
        (-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw)
    )
    bot = []
    top = []
    for cl, cw in corners:
        px = cx + cl * tx + cw * ux
        py = cy + cl * ty + cw * uy
        bot.append(mesh.add_vertex(px, py, z0))
        top.append(mesh.add_vertex(px, py, z0 + height_z))
    for i in range(4):
        j = (i + 1) % 4
        mesh.add_quad(bot[i], bot[j], top[j], top[i])
    mesh.add_quad(top[0], top[1], top[2], top[3])


def _add_terrace_pergola(pergola_mesh, awning_mesh, cx, cy, cz, ux, uy,
                         length_t=5.2, depth_r=2.8, height_z=2.45, with_awning=True):
    """Add an architectural cedar shade pergola + optional fabric patio canopy."""
    tx, ty = -uy, ux
    post_w = 0.16
    hl = 0.45 * length_t
    hd = 0.42 * depth_r
    # 4 corner timber posts
    for sl in (-hl, hl):
        for sd in (-hd, hd):
            px = cx + sl * tx + sd * ux
            py = cy + sl * ty + sd * uy
            _add_oriented_box(pergola_mesh, px, py, cz, post_w, post_w, height_z, ux, uy)
    # 2 longitudinal timber beams + 3 cross rafters
    for sd in (-hd, hd):
        px = cx + sd * ux
        py = cy + sd * uy
        _add_oriented_box(
            pergola_mesh, px, py, cz + height_z - 0.12, length_t, 0.14, 0.18, ux, uy
        )
    for sl in (-hl * 0.7, 0.0, hl * 0.7):
        px = cx + sl * tx
        py = cy + sl * ty
        _add_oriented_box(
            pergola_mesh, px, py, cz + height_z + 0.04, 0.12, depth_r * 1.05, 0.10, ux, uy
        )
    if with_awning:
        _add_oriented_box(
            awning_mesh, cx, cy, cz + height_z + 0.13,
            length_t * 0.92, depth_r * 0.88, 0.07, ux, uy,
        )


def build_stochastic_terrace_life(
    ext_rings,
    int_rings,
    center_pt=(0.0, 0.0, 0.0),
    seed=1971,
    density_scale=1.0,
    ramp_sector_range=(-0.05, 0.5 * math.pi + 0.05),
):
    """Populate exterior and interior terraces with staggered, stochastic trees,
    shrubs, cedar pergolas, and personalized patio awnings for a lived-in look.

    Strictly excludes the vehicular switchback ramp sector on exterior terraces
    so no vegetation or structure ever intrudes on the roadbed.
    """
    rng = random.Random(seed)
    foliage_deep = Mesh()
    foliage_lush = Mesh()
    foliage_gold = Mesh()
    trunks = Mesh()
    pergolas = Mesh()
    awnings = Mesh()

    species_meshes = (foliage_deep, foliage_lush, foliage_gold)
    ext_tree_count = 0
    int_tree_count = 0
    pergola_count = 0
    awning_count = 0

    cx, cy, _ = center_pt
    ramp_lo, ramp_hi = ramp_sector_range
    golden_step = 2.399963229728653  # golden angle in radians for natural staggering

    def _pick_species(level_frac, theta):
        # Rich mix of deep oak/emerald (48%), sunlit Midwest maple (38%), warm gold accent (14%)
        u = rng.random() + 0.06 * math.sin(theta * 2.0 + level_frac * 5.0)
        if u < 0.48:
            return species_meshes[0]
        if u < 0.86:
            return species_meshes[1]
        return species_meshes[2]

    # 1. Exterior terraces (all 50 tiers, avoiding switchback ramp quadrant)
    n_ext = len(ext_rings)
    for lvl_idx, (outer_pts, _, _, inner_pts, _) in enumerate(ext_rings):
        n_pts = len(outer_pts)
        if n_pts < 8:
            continue
        lvl_frac = lvl_idx / max(1, n_ext - 1)
        # Approximate circumferential spacing (~22-34 m depending on density_scale)
        sample_p = outer_pts[0]
        r_approx = math.hypot(sample_p[0] - cx, sample_p[1] - cy)
        circum = 2.0 * math.pi * r_approx
        # Cluster modulation waves create organic neighborhood groves vs open sunlit patios
        cluster_phase = lvl_idx * golden_step
        n_slots = max(12, int((circum / 28.0) * density_scale))
        stride = max(1, n_pts // n_slots)
        offset = int((lvl_idx * 13) % max(1, stride))

        for k in range(offset, n_pts, stride):
            ox, oy, oz = outer_pts[k]
            ix, iy, _ = inner_pts[k]
            dx, dy = ox - cx, oy - cy
            d = math.hypot(dx, dy)
            if d < 1e-6:
                continue
            th = math.atan2(dy, dx)
            if th < 0.0:
                th += 2.0 * math.pi
            # Strict ramp-sector clearance on exterior terraces
            if ramp_lo <= th <= ramp_hi or (th >= 2.0 * math.pi + ramp_lo):
                continue

            ux, uy = dx / d, dy / d
            # Spatial neighborhood grove wave (staggered across levels & azimuth)
            grove_wave = 0.5 + 0.5 * math.sin(th * 5.0 + cluster_phase) * math.cos(
                th * 3.0 - lvl_frac * 9.0
            )
            # Southern/western sunny terraces get slightly lusher plantings
            sun_bias = 0.12 * (-math.sin(th) - 0.5 * math.cos(th))
            p_tree = min(0.88, max(0.18, 0.42 + 0.34 * grove_wave + sun_bias))

            if rng.random() < p_tree:
                # Plant tucked near outer planter strip (0.15..0.46 across tread from outer rim)
                t_in = rng.uniform(0.14, 0.46)
                px = ox + (ix - ox) * t_in
                py = oy + (iy - oy) * t_in
                # Vary size organically from compact patio shrubs to stately 5.5 m terrace trees
                is_canopy = rng.random() < 0.58
                rad = rng.uniform(1.85, 3.05) if is_canopy else rng.uniform(1.05, 1.75)
                ht = rng.uniform(3.4, 5.6) if is_canopy else rng.uniform(1.7, 3.0)
                _add_organic_tree(
                    _pick_species(lvl_frac, th),
                    trunks,
                    px, py, oz + 0.08,
                    radius=rad, height=ht, rng=rng,
                    lobes=3 if is_canopy else 2,
                )
                ext_tree_count += 1
            elif rng.random() < 0.34:
                # Personalized cedar terrace pergola + optional shaded canvas awning
                t_in = rng.uniform(0.45, 0.72)
                px = ox + (ix - ox) * t_in
                py = oy + (iy - oy) * t_in
                has_awning = rng.random() < 0.65
                _add_terrace_pergola(
                    pergolas, awnings, px, py, oz + 0.02, ux, uy,
                    length_t=rng.uniform(4.2, 6.8),
                    depth_r=rng.uniform(2.4, 3.3),
                    height_z=rng.uniform(2.35, 2.65),
                    with_awning=has_awning,
                )
                pergola_count += 1
                if has_awning:
                    awning_count += 1

    # 2. Interior amphitheater terraces (lush hanging gardens around the 360-deg bowl)
    n_int = len(int_rings)
    for lvl_idx, (outer_pts, _, _, inner_pts, _) in enumerate(int_rings[1:-1], start=1):
        n_pts = len(outer_pts)
        if n_pts < 8:
            continue
        lvl_frac = lvl_idx / max(1, n_int - 1)
        sample_p = outer_pts[0]
        r_approx = math.hypot(sample_p[0] - cx, sample_p[1] - cy)
        circum = 2.0 * math.pi * r_approx
        cluster_phase = lvl_idx * golden_step * 1.3
        n_slots = max(10, int((circum / 26.0) * density_scale))
        stride = max(1, n_pts // n_slots)
        offset = int((lvl_idx * 17) % max(1, stride))

        for k in range(offset, n_pts, stride):
            ox, oy, oz = outer_pts[k]
            ix, iy, _ = inner_pts[k]
            th = math.atan2(oy - cy, ox - cx)
            grove_wave = 0.5 + 0.5 * math.sin(th * 6.0 + cluster_phase)
            if rng.random() < (0.36 + 0.36 * grove_wave):
                t_in = rng.uniform(0.22, 0.58)
                px = ox + (ix - ox) * t_in
                py = oy + (iy - oy) * t_in
                rad = rng.uniform(1.15, 2.25)
                ht = rng.uniform(2.0, 4.1)
                _add_organic_tree(
                    _pick_species(lvl_frac, th),
                    trunks,
                    px, py, oz + 0.06,
                    radius=rad, height=ht, rng=rng, lobes=2,
                )
                int_tree_count += 1

    stats = {
        "seed": seed,
        "exterior_trees": ext_tree_count,
        "interior_trees": int_tree_count,
        "pergolas": pergola_count,
        "awnings": awning_count,
    }
    return foliage_deep, foliage_lush, foliage_gold, trunks, pergolas, awnings, stats


def _add_box(mesh, cx, cy, z0, sx, sy, sz):
    """Add an axis-aligned architectural massing block."""
    hx, hy = sx * 0.5, sy * 0.5
    v0 = mesh.add_vertex(cx - hx, cy - hy, z0)
    v1 = mesh.add_vertex(cx + hx, cy - hy, z0)
    v2 = mesh.add_vertex(cx + hx, cy + hy, z0)
    v3 = mesh.add_vertex(cx - hx, cy + hy, z0)
    v4 = mesh.add_vertex(cx - hx, cy - hy, z0 + sz)
    v5 = mesh.add_vertex(cx + hx, cy - hy, z0 + sz)
    v6 = mesh.add_vertex(cx + hx, cy + hy, z0 + sz)
    v7 = mesh.add_vertex(cx - hx, cy + hy, z0 + sz)
    mesh.add_quad(v0, v1, v5, v4)
    mesh.add_quad(v1, v2, v6, v5)
    mesh.add_quad(v2, v3, v7, v6)
    mesh.add_quad(v3, v0, v4, v7)
    mesh.add_quad(v4, v5, v6, v7)


def build_central_park_features(center_pt, floor_radius, floor_z, field, ring_n=128, seed=1971):
    """Build an organic central reflecting lagoon, sculpted domed civic pavilion,
    perimeter boardwalk, and multi-species organic park tree groves at z=0."""
    rng = random.Random(seed + 7)
    cx, cy, cz = center_pt
    n = max(48, ring_n)
    water_pts = []
    shore_out = []
    for i in range(n):
        th = 2.0 * math.pi * i / n
        r_var = floor_radius * (
            0.44 + 0.08 * math.cos(2.0 * th - 0.6) + 0.04 * math.sin(3.0 * th + 0.4)
        )
        ca, sa = math.cos(th), math.sin(th)
        water_pts.append((cx + r_var * ca, cy + r_var * sa, cz + floor_z + 0.14))
        shore_out.append((cx + (r_var + 3.2) * ca, cy + (r_var + 3.2) * sa, cz + floor_z + 0.34))
    water = fan_disc((cx, cy, cz + floor_z + 0.14), water_pts)

    # Sculpted stepped civic pavilion with low domed roof, perimeter boardwalk & radial footbridges
    pavilion = Mesh()
    pavilion.extend(ring_strip(shore_out, [(x, y, z + 0.16) for x, y, z in water_pts]))
    for r_fac, z_bot, z_top in (
        (0.18, 0.18, 1.5), (0.14, 1.5, 3.2), (0.10, 3.2, 7.4), (0.065, 7.4, 9.6)
    ):
        r_b = geo.ring_points(center_pt, floor_radius * r_fac, floor_z + z_bot, field, 48)
        r_t = geo.ring_points(center_pt, floor_radius * (r_fac * 0.86), floor_z + z_top, field, 48)
        pavilion.extend(ring_strip(r_b, r_t))
        pavilion.extend(fan_disc((cx, cy, cz + floor_z + z_top), r_t))

    for ang_deg in (20, 110, 200, 290):
        ang = math.radians(ang_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        nx, ny = -sa, ca
        hw = 3.2
        r_in = floor_radius * 0.16
        r_out = floor_radius * 0.66
        segs = 10
        prev = None
        for s in range(segs + 1):
            t = s / segs
            r = r_in + (r_out - r_in) * t
            arch_z = floor_z + 1.0 + 1.6 * math.sin(math.pi * t)
            px, py = cx + r * ca, cy + r * sa
            vl = pavilion.add_vertex(px - nx * hw, py - ny * hw, cz + arch_z)
            vr = pavilion.add_vertex(px + nx * hw, py + ny * hw, cz + arch_z)
            if prev is not None:
                pavilion.add_quad(prev[0], prev[1], vr, vl)
            prev = (vl, vr)

    # Lush organic broadleaf tree groves scattered stochastically around the park meadow
    p_deep = Mesh()
    p_lush = Mesh()
    p_gold = Mesh()
    p_trunks = Mesh()
    species = (p_deep, p_lush, p_gold)
    park_tree_count = 0
    for ring_frac, count in ((0.61, 30), (0.74, 44), (0.87, 58)):
        for i in range(count):
            th = (2.0 * math.pi * i / count) + rng.uniform(-0.08, 0.08)
            if any(abs(((math.degrees(th) - b + 180) % 360) - 180) < 8.5 for b in (20, 110, 200, 290)):
                continue
            r = floor_radius * ring_frac * rng.uniform(0.92, 1.05)
            tx = cx + r * math.cos(th)
            ty = cy + r * math.sin(th)
            rad = rng.uniform(4.2, 7.6)
            ht = rng.uniform(6.8, 12.2)
            u = rng.random()
            sp = species[0] if u < 0.45 else (species[1] if u < 0.82 else species[2])
            _add_organic_tree(sp, p_trunks, tx, ty, cz + floor_z + 0.05,
                              radius=rad, height=ht, rng=rng, lobes=3)
            park_tree_count += 1

    return water, pavilion, p_deep, p_lush, p_gold, p_trunks, park_tree_count


def build_mississippi_context(site_radius=804.672, extent=14000.0, seed=1971,
                              include_forest=True):
    """Build surrounding East St. Louis alluvial floodplain terrain (28 km wide so
    no horizon edges appear), sinuous Mississippi River, riparian forest groves,
    radial transit avenues, true-scale Gateway Arch (192 m), and St. Louis skyline."""
    rng = random.Random(seed + 19)
    terrain = Mesh()
    grid_n = 110
    step = (2.0 * extent) / grid_n

    def river_center_x(y):
        return -1580.0 + 320.0 * math.sin(y / 1600.0) - 120.0 * math.cos(y / 850.0)

    def ground_z(x, y):
        r = math.hypot(x, y)
        if r < site_radius * 1.06:
            return -0.35
        rx = river_center_x(y)
        dist_river = abs(x - rx)
        river_half_w = 250.0
        if dist_river < river_half_w:
            return -6.5
        bank_t = min(1.0, (dist_river - river_half_w) / 180.0)
        bluff = 0.0
        if x > 1800.0:
            bluff = 48.0 * min(1.0, ((x - 1800.0) / (extent - 1800.0))) ** 1.25
        elif x < -2600.0:
            bluff = 36.0 * min(1.0, ((-x - 2600.0) / (extent - 2600.0))) ** 1.3
        undulation = (
            2.6 * math.sin(x / 850.0) * math.cos(y / 920.0)
            + 1.3 * math.cos((x + y) / 520.0)
        )
        pad_blend = min(1.0, (r - site_radius * 1.06) / 300.0)
        z_land = -0.35 + pad_blend * (undulation + bluff)
        return -6.5 * (1.0 - bank_t) + z_land * bank_t

    grid_idx = {}
    for ix in range(grid_n + 1):
        x = -extent + ix * step
        for iy in range(grid_n + 1):
            y = -extent + iy * step
            grid_idx[(ix, iy)] = terrain.add_vertex(x, y, ground_z(x, y))

    for ix in range(grid_n):
        for iy in range(grid_n):
            terrain.add_quad(
                grid_idx[(ix, iy)],
                grid_idx[(ix + 1, iy)],
                grid_idx[(ix + 1, iy + 1)],
                grid_idx[(ix, iy + 1)],
            )

    # Mississippi River water surface ribbon
    river = Mesh()
    r_steps = 120
    r_half_w = 300.0
    left_pts = []
    right_pts = []
    for k in range(r_steps + 1):
        y = -extent + (2.0 * extent) * k / r_steps
        rx = river_center_x(y)
        left_pts.append((rx - r_half_w, y, -2.0))
        right_pts.append((rx + r_half_w, y, -2.0))
    for k in range(r_steps):
        v0 = river.add_vertex(*left_pts[k])
        v1 = river.add_vertex(*right_pts[k])
        v2 = river.add_vertex(*right_pts[k + 1])
        v3 = river.add_vertex(*left_pts[k + 1])
        river.add_quad(v0, v1, v2, v3)

    # Radial transit boulevards connecting the crater base outward
    roads = Mesh()
    for ang_deg in (0, 60, 120, 240, 300):
        ang = math.radians(ang_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        nx, ny = -sa, ca
        road_half_w = 14.0
        r_start = site_radius * 0.99
        r_end = site_radius + 3600.0
        segs = 28
        prev_l = prev_r = None
        for s in range(segs + 1):
            r = r_start + (r_end - r_start) * s / segs
            cx_ = r * ca
            cy_ = r * sa
            z = ground_z(cx_, cy_) + 0.38
            pl = roads.add_vertex(cx_ - nx * road_half_w, cy_ - ny * road_half_w, z)
            pr = roads.add_vertex(cx_ + nx * road_half_w, cy_ + ny * road_half_w, z)
            if prev_l is not None:
                roads.add_quad(prev_l, prev_r, pr, pl)
            prev_l, prev_r = pl, pr

    # True-scale Gateway Arch (192 m tall, 192 m span) on the west bank of the river
    arch = Mesh()
    arch_x = -2120.0
    arch_y = 260.0
    arch_h = 192.0
    arch_half_span = 96.0
    arch_segs = 36
    c_param = 2.99
    denom = math.cosh(c_param) - 1.0
    arch_pts = []
    for s in range(arch_segs + 1):
        u = -1.0 + 2.0 * s / arch_segs
        y = arch_y + u * arch_half_span
        z = max(0.0, arch_h * (1.0 - (math.cosh(c_param * u) - 1.0) / denom))
        arch_pts.append((arch_x, y, z))
    for s in range(arch_segs):
        u_mid = abs(-1.0 + 2.0 * (s + 0.5) / arch_segs)
        rad = 3.2 + 5.0 * u_mid
        _add_strut(arch, arch_pts[s], arch_pts[s + 1], rad)

    # Stepped true-scale St. Louis downtown skyline massing behind the Gateway Arch
    skyline = Mesh()
    towers = [
        (-2540, 380, 56, 56, 181.0),   # One Metropolitan Square
        (-2480, 210, 52, 46, 150.0),   # AT&T Center
        (-2620, 140, 48, 46, 140.0),   # Thomas F. Eagleton Courthouse
        (-2460, 520, 48, 44, 128.0),   # Bank of America Plaza
        (-2580, 280, 44, 40, 120.0),
        (-2420, 80, 42, 42, 108.0),
        (-2520, -40, 46, 44, 98.0),
        (-2660, 460, 50, 46, 92.0),
        (-2390, 360, 40, 38, 86.0),
        (-2610, -160, 48, 42, 82.0),
        (-2480, 660, 46, 44, 78.0),
        (-2720, 260, 54, 50, 76.0),
        (-2440, -240, 44, 40, 72.0),
        (-2560, 790, 50, 46, 68.0),
        (-2760, 40, 52, 48, 65.0),
        (-2360, 620, 40, 40, 62.0),
        (-2680, 610, 48, 44, 58.0),
        (-2420, -380, 46, 44, 56.0),
        (-2520, 920, 48, 46, 52.0),
        (-2640, -320, 50, 46, 50.0),
        (-2450, 1050, 46, 42, 46.0),
        (-2580, -480, 48, 44, 48.0),
    ]
    for tx, ty, sx, sy, sz in towers:
        z_base = ground_z(tx, ty) - 1.0
        # Stepped podium + main shaft + crown setback for crisp architectural silhouette
        _add_box(skyline, tx, ty, z_base, sx * 1.12, sy * 1.12, sz * 0.22)
        _add_box(skyline, tx, ty, z_base + sz * 0.22, sx * 0.92, sy * 0.92, sz * 0.64)
        _add_box(skyline, tx, ty, z_base + sz * 0.86, sx * 0.62, sy * 0.62, sz * 0.14)

    # Riparian forest groves lining both Mississippi riverbanks & East St. Louis greenbelt
    rf_deep = Mesh()
    rf_lush = Mesh()
    rf_gold = Mesh()
    rf_trunks = Mesh()
    rf_count = 0
    if include_forest:
        species = (rf_deep, rf_lush, rf_gold)
        # Riverbank woods (both east and west banks near the visible framing corridor)
        for y in range(-2800, 3400, 72):
            rx = river_center_x(y)
            for side in (-1.0, 1.0):
                for _ in range(2):
                    tx = rx + side * rng.uniform(330.0, 520.0)
                    ty = y + rng.uniform(-35.0, 35.0)
                    # Keep the Gateway Arch grounds open immediately around the Arch legs
                    if math.hypot(tx - arch_x, ty - arch_y) < 165.0:
                        continue
                    if math.hypot(tx, ty) < site_radius * 1.08:
                        continue
                    rad = rng.uniform(11.0, 21.0)
                    ht = rng.uniform(15.0, 26.0)
                    u = rng.random()
                    sp = species[0] if u < 0.50 else (species[1] if u < 0.84 else species[2])
                    _add_organic_tree(sp, rf_trunks, tx, ty, ground_z(tx, ty) - 0.2,
                                      radius=rad, height=ht, rng=rng, lobes=2)
                    rf_count += 1
        # Greenbelt park ring immediately encircling the 1-mile crater base
        for i in range(96):
            th = (2.0 * math.pi * i / 96.0) + rng.uniform(-0.02, 0.02)
            # Clear the 5 radial transit boulevards
            if any(abs(((math.degrees(th) - a + 180) % 360) - 180) < 3.5 for a in (0, 60, 120, 240, 300)):
                continue
            r = site_radius + rng.uniform(32.0, 185.0)
            tx = r * math.cos(th)
            ty = r * math.sin(th)
            rad = rng.uniform(8.5, 16.5)
            ht = rng.uniform(12.0, 21.0)
            u = rng.random()
            sp = species[0] if u < 0.48 else (species[1] if u < 0.82 else species[2])
            _add_organic_tree(sp, rf_trunks, tx, ty, ground_z(tx, ty) - 0.1,
                              radius=rad, height=ht, rng=rng, lobes=2)
            rf_count += 1

    return terrain, river, roads, arch, skyline, (rf_deep, rf_lush, rf_gold, rf_trunks, rf_count)


def build_architectural_surrogate(
    preset=None,
    center_pt=(0.0, 0.0, 0.0),
    ring_n=256,
    include_dome=True,
    include_context=True,
    include_vegetation=True,
    vegetation_seed=1971,
):
    """Build the full high-resolution architectural assembly for rendering & analysis."""
    if preset is None:
        preset = get_architectural_preset()

    field = geo.WobbleField(preset["wobble"])
    ext_tread = preset["terrace_tread_depth"]
    int_tread = preset.get("interior_tread_depth", ext_tread)

    ext_radii = geo.compute_level_radii(
        preset["site_radius"], preset["crater_rim_radius"],
        preset["level_count"], ext_tread, preset["radial_profile"],
    )
    ext_tread_meshes, ext_riser_meshes, ext_rings = terraces.build_terrace_domain(
        center_pt, ext_radii, 0.0, preset["crater_depth"],
        ext_tread, field,
        skip_first_tread=False, skip_last_tread=False,
        ring_n=ring_n,
    )

    central_floor_z = preset["crater_depth"] - preset["interior_depth"]
    int_radii = geo.compute_level_radii(
        preset["crater_rim_radius"], preset["central_floor_radius"],
        preset["interior_level_count"], int_tread, preset["radial_profile"],
    )
    int_tread_meshes, int_riser_meshes, int_rings = terraces.build_terrace_domain(
        center_pt, int_radii, preset["crater_depth"], central_floor_z,
        int_tread, field,
        skip_first_tread=True, skip_last_tread=True,
        ring_n=ring_n,
    )

    central_floor_mesh = terraces.build_central_floor(
        center_pt, preset["central_floor_radius"], central_floor_z, field, ring_n=ring_n
    )

    riser_point_pairs = [
        (ext_rings[i][3], ext_rings[i + 1][0]) for i in range(len(ext_rings) - 1)
    ]
    residential_blocks = residential.build_residential_massing(
        riser_point_pairs, preset.get("residential_depth", 12.0), center_pt
    )

    check_rings = terraces.build_check_rings(
        center_pt, ext_radii, 0.0, preset["crater_depth"], ext_tread, field,
    )
    path_pts, max_grade, ribbon_mesh = ramp_mod.build_switchback_and_ribbon(
        center_pt, check_rings, preset["max_ramp_grade"], preset["grade_tolerance"],
        preset["road_width"], preset["edge_clearance"], preset["turnaround_radius"],
        preset["dwell_turn_fraction"], field,
        surface_z_offset=preset.get("ramp_z_offset", 0.12),
    )

    ext_planters = build_terrace_planters(ext_rings, planter_width=1.45, planter_height=0.55,
                                          center_pt=center_pt)
    int_planters = build_terrace_planters(int_rings[1:-1], planter_width=1.0, planter_height=0.45,
                                          center_pt=center_pt)
    (
        central_water, civic_pavilion,
        p_deep, p_lush, p_gold, p_trunks, park_tree_count,
    ) = build_central_park_features(
        center_pt, preset["central_floor_radius"], central_floor_z, field,
        ring_n=ring_n // 2, seed=vegetation_seed,
    )

    foliage_deep = p_deep
    foliage_lush = p_lush
    foliage_gold = p_gold
    tree_trunks = p_trunks
    terrace_pergolas = Mesh()
    terrace_awnings = Mesh()
    veg_stats = {
        "seed": vegetation_seed,
        "exterior_trees": 0,
        "interior_trees": 0,
        "park_trees": park_tree_count,
        "riverfront_trees": 0,
        "pergolas": 0,
        "awnings": 0,
    }
    if include_vegetation:
        density_scale = min(1.0, ring_n / 256.0)
        (
            t_deep, t_lush, t_gold, t_trunks, terrace_pergolas, terrace_awnings, t_stats
        ) = build_stochastic_terrace_life(
            ext_rings, int_rings, center_pt=center_pt,
            seed=vegetation_seed, density_scale=density_scale,
        )
        foliage_deep.extend(t_deep)
        foliage_lush.extend(t_lush)
        foliage_gold.extend(t_gold)
        tree_trunks.extend(t_trunks)
        veg_stats.update(t_stats)

    named_meshes = {
        "ext_treads": terraces.combine(ext_tread_meshes),
        "ext_risers": terraces.combine(ext_riser_meshes),
        "ext_planters": ext_planters,
        "int_treads": terraces.combine(int_tread_meshes),
        "int_risers": terraces.combine(int_riser_meshes),
        "int_planters": int_planters,
        "central_floor": central_floor_mesh or Mesh(),
        "central_water": central_water,
        "civic_pavilion": civic_pavilion,
        "foliage_deep": foliage_deep,
        "foliage_lush": foliage_lush,
        "foliage_gold": foliage_gold,
        "tree_trunks": tree_trunks,
        "terrace_pergolas": terrace_pergolas,
        "terrace_awnings": terrace_awnings,
        "residential_massing": terraces.combine(residential_blocks),
        "ramp_ribbon": ribbon_mesh,
    }

    dome_metrics = None
    if include_dome:
        dome_frame, dome_glazing, dome_metrics = build_geodesic_dome(
            center_pt,
            preset["crater_rim_radius"],
            preset["crater_depth"],
            rise_m=preset.get("dome_rise_m", 76.2),
            frequency=preset.get("dome_frequency", 5),
            wobble_field=field,
        )
        named_meshes["dome_frame"] = dome_frame
        named_meshes["dome_glazing"] = dome_glazing

    if include_context:
        terrain, river, roads, arch, skyline, rf_bundle = build_mississippi_context(
            site_radius=preset["site_radius"],
            seed=vegetation_seed,
            include_forest=include_vegetation,
        )
        rf_deep, rf_lush, rf_gold, rf_trunks, rf_count = rf_bundle
        named_meshes["terrain"] = terrain
        named_meshes["river"] = river
        named_meshes["transit_roads"] = roads
        named_meshes["gateway_arch"] = arch
        named_meshes["stl_skyline"] = skyline
        named_meshes["riverfront_foliage_deep"] = rf_deep
        named_meshes["riverfront_foliage_lush"] = rf_lush
        named_meshes["riverfront_foliage_gold"] = rf_gold
        named_meshes["riverfront_trunks"] = rf_trunks
        veg_stats["riverfront_trees"] = rf_count

    report = {
        "max_observed_grade": max_grade,
        "ext_levels": len(ext_rings),
        "int_levels": len(int_rings),
        "ring_n": ring_n,
        "ramp_path_points": len(path_pts),
        "ramp_ribbon_faces": len(ribbon_mesh),
        "residential_blocks": len(residential_blocks),
        "dome_metrics": dome_metrics,
        "vegetation_stats": veg_stats,
        "total_faces": sum(len(m) for m in named_meshes.values()),
    }
    return named_meshes, path_pts, report
