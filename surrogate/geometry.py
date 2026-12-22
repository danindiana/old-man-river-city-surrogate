"""Linux-native surrogate for the Rhino-only parts of
old_man_river_terraces_v8.py.

Pure-arithmetic pieces (radius_factor, compute_level_radii, WobbleField,
_validate) are ports with ZERO behavior change -- they never touched
RhinoCommon in v8 either. The parts that DID depend on RhinoCommon/Rhino-
app-only operations (NURBS ring curves + Intersection.CurveLine, Brep
lofts, Brep.CreatePlanarBreps, Brep.CreateFromOffsetFace, scriptcontext)
are reimplemented here as sampled polylines + analytic ray/segment
intersection + explicit quad meshes. See SESSION.md for the mapping
table and what this surrogate does NOT prove (identical behavior to
RhinoCommon's NURBS lofts/offsets).
"""

import math

ALLOWED_PROFILES = ("linear", "ease_in", "ease_out", "s_curve")
WOBBLE_A, WOBBLE_B = 0.03, 0.015

# v8's containment checks used a 1e-6 tolerance because they queried an
# actual NURBS curve (exact, no discretization error). This surrogate
# queries a sampled polygon instead -- even a fine one has a chord
# "sagitta" gap versus the true curve between vertices. CHECK_TOL is
# the surrogate's realistic replacement: containment violations smaller
# than this are treated as polygon-discretization noise, not real
# corridor breaches. suggested_ring_n() below chooses enough vertices
# to keep that sagitta well under CHECK_TOL at a given radius.
CHECK_TOL = 0.01  # 1 cm


def _is_finite_number(val):
    return (
        not isinstance(val, bool)
        and isinstance(val, (int, float))
        and math.isfinite(val)
    )


def _is_int(val):
    return not isinstance(val, bool) and isinstance(val, int)


def suggested_ring_n(radius, target_sagitta=0.001, min_n=96):
    """Vertex count so a regular n-gon inscribed at this radius has
    chord sagitta <= target_sagitta (default 1 mm). sagitta ~= R*dtheta^2/8."""
    if not _is_finite_number(radius):
        raise ValueError("radius must be a finite number")
    if not _is_finite_number(target_sagitta) or target_sagitta <= 0.0:
        raise ValueError("target_sagitta must be a finite number > 0")
    if not _is_int(min_n) or min_n < 3:
        raise ValueError("min_n must be an integer >= 3")
    if radius <= 0.0:
        return min_n
    dtheta = math.sqrt(8.0 * target_sagitta / radius)
    n = int(math.ceil(2.0 * math.pi / dtheta))
    return max(min_n, n)


# ---------------------------------------------------------------
# VALIDATION -- verbatim port + finite-number guards
# ---------------------------------------------------------------

def validate(level_count, interior_level_count, site_radius,
             crater_rim_radius, central_floor_radius, crater_depth,
             interior_depth, terrace_tread_depth, road_width,
             edge_clearance, turnaround_radius, max_ramp_grade,
             grade_tolerance, dwell_turn_fraction, wobble,
             radial_profile, residential_depth):
    errs = []

    if not _is_int(level_count) or level_count < 2:
        errs.append("level_count must be an integer >= 2")
    if not _is_int(interior_level_count) or interior_level_count < 2:
        errs.append("interior_level_count must be an integer >= 2")

    numeric_params = (
        ("site_radius", site_radius),
        ("crater_rim_radius", crater_rim_radius),
        ("central_floor_radius", central_floor_radius),
        ("crater_depth", crater_depth),
        ("interior_depth", interior_depth),
        ("terrace_tread_depth", terrace_tread_depth),
        ("road_width", road_width),
        ("edge_clearance", edge_clearance),
        ("turnaround_radius", turnaround_radius),
        ("max_ramp_grade", max_ramp_grade),
        ("grade_tolerance", grade_tolerance),
        ("dwell_turn_fraction", dwell_turn_fraction),
        ("wobble", wobble),
        ("residential_depth", residential_depth),
    )
    non_finite = [name for name, val in numeric_params if not _is_finite_number(val)]
    if non_finite:
        errs.append(
            "non-finite or non-numeric parameter(s): " + ", ".join(non_finite)
        )
        raise ValueError("Old Man River generator input error(s): " + "; ".join(errs))

    if not (site_radius > crater_rim_radius > 0):
        errs.append("require site_radius > crater_rim_radius > 0")
    if central_floor_radius < 0:
        errs.append("central_floor_radius must be >= 0")
    if central_floor_radius >= crater_rim_radius:
        errs.append("central_floor_radius must be < crater_rim_radius")
    if crater_depth <= 0:
        errs.append("crater_depth must be > 0")
    if interior_depth <= 0:
        errs.append("interior_depth must be > 0")
    if crater_depth - interior_depth < 0:
        errs.append("interior_depth exceeds crater_depth: central floor "
                    "would sit below site datum (z<0)")
    if terrace_tread_depth <= 0:
        errs.append("terrace_tread_depth must be > 0")
    if road_width <= 0:
        errs.append("road_width must be > 0")
    if edge_clearance < 0:
        errs.append("edge_clearance must be >= 0")
    if terrace_tread_depth < road_width + 2.0 * edge_clearance:
        errs.append("terrace_tread_depth must be >= road_width + 2*edge_clearance")
    if turnaround_radius <= 0:
        errs.append("turnaround_radius must be > 0")
    if 2.0 * turnaround_radius > terrace_tread_depth - road_width - 2.0 * edge_clearance:
        errs.append(
            "turnaround does not fit nominal tread: 2*turnaround_radius (%.3f) "
            "must be <= terrace_tread_depth - road_width - 2*edge_clearance (%.3f)"
            % (2.0 * turnaround_radius,
               terrace_tread_depth - road_width - 2.0 * edge_clearance)
        )
    min_field_factor = 1.0 - wobble * (WOBBLE_A + WOBBLE_B)
    usable_min = terrace_tread_depth * min_field_factor - road_width - 2.0 * edge_clearance
    if 2.0 * turnaround_radius > usable_min:
        errs.append(
            "turnaround does not fit worst-case wobble-scaled tread: "
            "2*turnaround_radius (%.3f) must be <= %.3f"
            % (2.0 * turnaround_radius, usable_min)
        )
    if max_ramp_grade <= 0:
        errs.append("max_ramp_grade must be > 0")
    if grade_tolerance < 0:
        errs.append("grade_tolerance must be >= 0")
    if not (0.0 < dwell_turn_fraction < 1.0):
        errs.append("dwell_turn_fraction must be strictly between 0 and 1")
    if not (0.0 <= wobble <= 1.0):
        errs.append("wobble must be in [0, 1]")
    if radial_profile not in ALLOWED_PROFILES:
        errs.append("radial_profile must be one of %s" % (ALLOWED_PROFILES,))
    if residential_depth < 0:
        errs.append("residential_depth must be >= 0")
    if errs:
        raise ValueError("Old Man River generator input error(s): " + "; ".join(errs))


# ---------------------------------------------------------------
# RADIAL PROFILE -- verbatim port
# ---------------------------------------------------------------

def radius_factor(t, profile):
    if profile not in ALLOWED_PROFILES:
        raise ValueError("radial_profile must be one of %s" % (ALLOWED_PROFILES,))
    if profile == "linear":
        return 1.0 - t
    if profile == "ease_in":
        return (1.0 - t) ** 2
    if profile == "ease_out":
        return 1.0 - t ** 2
    smooth = t * t * (3 - 2 * t)
    return 1.0 - smooth


def compute_level_radii(low_radius, high_radius, level_count,
                        tread_depth, radial_profile):
    if not _is_int(level_count) or level_count < 2:
        raise ValueError("level_count must be an integer >= 2")
    if not (_is_finite_number(low_radius) and _is_finite_number(high_radius)
            and _is_finite_number(tread_depth)):
        raise ValueError("low_radius, high_radius, and tread_depth must be finite")
    if tread_depth < 0.0:
        raise ValueError("tread_depth must be >= 0")
    if radial_profile not in ALLOWED_PROFILES:
        raise ValueError("radial_profile must be one of %s" % (ALLOWED_PROFILES,))

    n_intervals = level_count - 1
    total_run = abs(low_radius - high_radius)
    min_required = n_intervals * tread_depth
    if total_run < min_required - 1e-9:
        raise ValueError(
            "radial run %.3f cannot fit %d intervals at tread_depth %.3f "
            "(needs >= %.3f)." % (total_run, n_intervals, tread_depth, min_required)
        )
    extra_total = max(total_run - min_required, 0.0)
    weights = []
    for i in range(n_intervals):
        t0 = float(i) / n_intervals
        t1 = float(i + 1) / n_intervals
        w = abs(radius_factor(t0, radial_profile) - radius_factor(t1, radial_profile))
        weights.append(w)
    weight_sum = sum(weights) or 1.0

    direction = -1.0 if low_radius > high_radius else 1.0
    radii = [low_radius]
    for i in range(n_intervals):
        extra = extra_total * (weights[i] / weight_sum)
        step = tread_depth + extra
        radii.append(radii[-1] + direction * step)
    radii[-1] = high_radius
    return radii


# ---------------------------------------------------------------
# FIXED-PHASE WOBBLE FIELD -- verbatim port
# ---------------------------------------------------------------

class WobbleField(object):
    def __init__(self, wobble, phase3=0.0, phase7=1.3):
        if not (_is_finite_number(wobble) and _is_finite_number(phase3)
                and _is_finite_number(phase7)):
            raise ValueError("WobbleField parameters must be finite numbers")
        self.wobble = wobble
        self.phase3 = phase3
        self.phase7 = phase7

    def factor(self, ang):
        if self.wobble <= 0.0:
            return 1.0
        return (1.0
                + self.wobble * WOBBLE_A * math.sin(3.0 * ang + self.phase3)
                + self.wobble * WOBBLE_B * math.sin(7.0 * ang + self.phase7))


# ---------------------------------------------------------------
# SAMPLED RING (surrogate for make_ring_curve / Curve.CreateInterpolatedCurve)
#
# v8 fit a periodic NURBS curve through n=96 sampled points, THEN
# treated that curve as the ground truth boundary for ray intersection
# (actual_radius_on_ray). Since a degree-3 interpolated curve through
# 96 evenly-spaced points is extremely close to its own control
# polygon, this surrogate uses the sampled polygon directly as the
# boundary -- both as the renderable ring and as the intersection
# target -- which is geometrically consistent (no curve/polygon
# mismatch) rather than an approximation of a separate NURBS surface.
# ---------------------------------------------------------------

def ring_points(center_pt, radius, height, field, n=96):
    if not _is_int(n) or n < 3:
        raise ValueError("ring vertex count n must be an integer >= 3")
    if not (_is_finite_number(radius) and _is_finite_number(height)):
        raise ValueError("radius and height must be finite numbers")
    if radius < 0.0:
        raise ValueError("radius must be >= 0")
    cx, cy, cz = center_pt
    pts = []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        r = radius * field.factor(ang)
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang), cz + height))
    return pts


# ---------------------------------------------------------------
# ACTUAL-BOUNDARY LOOKUP -- surrogate for actual_radius_on_ray().
# Replaces Intersection.CurveLine with analytic ray/segment
# intersection against the sampled ring polygon. Same contract as v8:
# forward-ray hits only, closest candidate to nominal_guess, RAISES on
# no intersection rather than falling back silently.
# ---------------------------------------------------------------

def actual_radius_on_ray(ring_pts, center_pt, ang, nominal_guess):
    n = len(ring_pts)
    if n < 3:
        raise ValueError("ring_pts must contain at least 3 vertices")
    if not (_is_finite_number(ang) and _is_finite_number(nominal_guess)):
        raise ValueError("ang and nominal_guess must be finite numbers")
    cx, cy, _ = center_pt
    dx, dy = math.cos(ang), math.sin(ang)
    candidates = []
    for i in range(n):
        p1 = ring_pts[i]
        p2 = ring_pts[(i + 1) % n]
        ex, ey = p2[0] - p1[0], p2[1] - p1[1]
        rx, ry = p1[0] - cx, p1[1] - cy
        det = ex * dy - ey * dx
        if abs(det) < 1e-12:
            continue
        t = (ex * ry - ey * rx) / det
        s = (dx * ry - dy * rx) / det
        if t <= 0.0 or s < -1e-9 or s > 1.0 + 1e-9:
            continue
        candidates.append(t)  # dx,dy is unit -> t == radius along ray
    if not candidates:
        raise RuntimeError(
            "Radial ray did not intersect terrace boundary at angle=%.6f "
            "(nominal guess=%.3f). This is a real verification failure, "
            "not silently approximated." % (ang, nominal_guess)
        )
    return min(candidates, key=lambda r: abs(r - nominal_guess))


# ---------------------------------------------------------------
# CONTAINMENT -- verbatim logic, ported onto ring_points/actual_radius_on_ray
# ---------------------------------------------------------------

def band_bounds_actual(inner_actual, outer_actual, edge_clearance, road_width):
    half_w = 0.5 * road_width
    lo = inner_actual + edge_clearance + half_w
    hi = outer_actual - edge_clearance - half_w
    return lo, hi


def _climb_interpolated_radii(pt, center_pt, z_i, rise,
                              outer_ring_i, outer_nominal_i,
                              outer_ring_ip1, outer_nominal_ip1,
                              inner_ring_i, inner_nominal_i,
                              inner_ring_ip1, inner_nominal_ip1):
    dx, dy = pt[0] - center_pt[0], pt[1] - center_pt[1]
    r = math.hypot(dx, dy)
    ang = math.atan2(dy, dx)
    rel_z = pt[2] - center_pt[2]
    u = (rel_z - z_i) / rise if abs(rise) > 1e-9 else 0.0
    u = min(max(u, 0.0), 1.0)

    outer_a = (1.0 - u) * actual_radius_on_ray(outer_ring_i, center_pt, ang, outer_nominal_i) \
        + u * actual_radius_on_ray(outer_ring_ip1, center_pt, ang, outer_nominal_ip1)
    inner_a = (1.0 - u) * actual_radius_on_ray(inner_ring_i, center_pt, ang, inner_nominal_i) \
        + u * actual_radius_on_ray(inner_ring_ip1, center_pt, ang, inner_nominal_ip1)
    return r, ang, u, inner_a, outer_a


def check_point_centerline(pt, center_pt, outer_ring, outer_nominal,
                           inner_ring, inner_nominal, edge_clearance,
                           road_width, label):
    dx, dy = pt[0] - center_pt[0], pt[1] - center_pt[1]
    r = math.hypot(dx, dy)
    ang = math.atan2(dy, dx)
    outer_actual = actual_radius_on_ray(outer_ring, center_pt, ang, outer_nominal)
    inner_actual = actual_radius_on_ray(inner_ring, center_pt, ang, inner_nominal)
    lo, hi = band_bounds_actual(inner_actual, outer_actual, edge_clearance, road_width)
    if not (lo - CHECK_TOL <= r <= hi + CHECK_TOL):
        raise RuntimeError(
            "%s out of band: r=%.3f allowed=[%.3f, %.3f] at ang=%.3f"
            % (label, r, lo, hi, ang)
        )


def check_flat_edge_point(pt, center_pt, outer_ring, outer_nominal,
                          inner_ring, inner_nominal, edge_clearance, label):
    dx, dy = pt[0] - center_pt[0], pt[1] - center_pt[1]
    r = math.hypot(dx, dy)
    ang = math.atan2(dy, dx)
    outer_actual = actual_radius_on_ray(outer_ring, center_pt, ang, outer_nominal)
    inner_actual = actual_radius_on_ray(inner_ring, center_pt, ang, inner_nominal)
    lo = inner_actual + edge_clearance
    hi = outer_actual - edge_clearance
    if not (lo - CHECK_TOL <= r <= hi + CHECK_TOL):
        raise RuntimeError(
            "%s edge out of band: r=%.3f allowed=[%.3f, %.3f] at ang=%.3f"
            % (label, r, lo, hi, ang)
        )


def check_climb_centerline_point(pt, center_pt, z_i, z_ip1, rise,
                                 outer_ring_i, outer_nominal_i,
                                 outer_ring_ip1, outer_nominal_ip1,
                                 inner_ring_i, inner_nominal_i,
                                 inner_ring_ip1, inner_nominal_ip1,
                                 edge_clearance, road_width, label):
    del z_ip1  # kept in signature for symmetry with check_climb_edge_point
    r, ang, u, inner_a, outer_a = _climb_interpolated_radii(
        pt, center_pt, z_i, rise,
        outer_ring_i, outer_nominal_i, outer_ring_ip1, outer_nominal_ip1,
        inner_ring_i, inner_nominal_i, inner_ring_ip1, inner_nominal_ip1,
    )
    lo, hi = band_bounds_actual(inner_a, outer_a, edge_clearance, road_width)
    if not (lo - CHECK_TOL <= r <= hi + CHECK_TOL):
        raise RuntimeError(
            "%s out of band at u=%.2f: r=%.3f allowed=[%.3f, %.3f] at ang=%.3f"
            % (label, u, r, lo, hi, ang)
        )


def check_climb_edge_point(pt, center_pt, z_i, z_ip1, rise,
                           outer_ring_i, outer_nominal_i,
                           outer_ring_ip1, outer_nominal_ip1,
                           inner_ring_i, inner_nominal_i,
                           inner_ring_ip1, inner_nominal_ip1,
                           edge_clearance, label):
    del z_ip1  # kept in signature for backwards compatibility
    r, ang, u, inner_a, outer_a = _climb_interpolated_radii(
        pt, center_pt, z_i, rise,
        outer_ring_i, outer_nominal_i, outer_ring_ip1, outer_nominal_ip1,
        inner_ring_i, inner_nominal_i, inner_ring_ip1, inner_nominal_ip1,
    )
    lo = inner_a + edge_clearance
    hi = outer_a - edge_clearance
    if not (lo - CHECK_TOL <= r <= hi + CHECK_TOL):
        raise RuntimeError(
            "%s edge out of band at u=%.2f: r=%.3f allowed=[%.3f, %.3f] "
            "at ang=%.3f" % (label, u, r, lo, hi, ang)
        )


# ---------------------------------------------------------------
# GRADE CHECK -- polyline segment slopes replace TangentAt sampling
# ---------------------------------------------------------------

def max_grade_on_polyline(pts):
    maximum = 0.0
    for i in range(len(pts) - 1):
        x0, y0, z0 = pts[i]
        x1, y1, z1 = pts[i + 1]
        horizontal = math.hypot(x1 - x0, y1 - y0)
        dz = abs(z1 - z0)
        if horizontal <= 1e-9:
            if dz <= 1e-9:
                continue  # coincident duplicate point, not a vertical step
            return float("inf")
        g = dz / horizontal
        if g > maximum:
            maximum = g
    return maximum


def verify_climb_monotonic(pts, z_i, z_ip1, rise, z_tol=CHECK_TOL):
    lo_z, hi_z = min(z_i, z_ip1) - z_tol, max(z_i, z_ip1) + z_tol
    rise_sign = 1.0 if rise > 0.0 else (-1.0 if rise < 0.0 else 0.0)
    prev_z = None
    for p in pts:
        z = p[2]
        if not _is_finite_number(z):
            raise RuntimeError("Climb curve contains non-finite elevation")
        if z < lo_z or z > hi_z:
            raise RuntimeError(
                "Climb curve overshoots its elevation interval: z=%.4f "
                "not in [%.4f, %.4f]" % (z, lo_z, hi_z)
            )
        if prev_z is not None and rise_sign != 0.0 and (z - prev_z) * rise_sign < -z_tol:
            raise RuntimeError("Climb curve reverses vertical direction at z=%.4f" % z)
        prev_z = z
