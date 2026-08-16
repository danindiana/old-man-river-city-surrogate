"""
Old Man River's City -- Crater/Terrace Mass Generator (v8 / v7.1 patch)
==========================================================================
GhPython component script (Rhino 7/8). Also runs standalone in
Rhino's Python editor.

WHAT CHANGED FROM V7
------------------------------------------------------------------
1. actual_radius_on_ray() REPLACES _actual_radius_at_angle(). The old
   function used Curve.ClosestPoint(guess), which minimizes Euclidean
   distance to the guess point and does NOT constrain the result to
   lie on the ray at the requested angle -- the name promised
   something the implementation didn't do. This version intersects
   the actual ring curve with an infinite radial line
   (Intersection.CurveLine) at the requested angle, keeps only
   forward-ray hits (radial . direction > 0), and picks the branch
   closest to the analytic guess if more than one hit exists. If NO
   valid intersection is found, it RAISES rather than silently
   falling back to the nominal analytic value -- a lookup failure is
   a real verification failure, not something to paper over.
2. Climb ribbon edges are now checked with a DEDICATED verifier that
   recovers each edge point's own progress u from its Z coordinate
   and interpolates the real outer/inner boundary radii between
   level i and level i+1 at THAT edge point's own angle -- matching
   exactly what the centerline check already did. v7's edge check
   reused add_ribbon_for_segment with a fixed (outer_ring_ip1,
   inner_ring_i) pair, which is a wider static band than the
   intended moving corridor and didn't actually verify climb edges
   against progress-correct boundaries.
3. dwell_turn_fraction is now validated to (0.0, 1.0) exclusive --
   0 would produce coincident landing points (curve fit failure downstream
   is not an acceptable substitute for a clear upfront validation
   message), and 1 risks an awkward closed-loop landing inside an
   otherwise open path.

PARAMETER SET: unchanged from v7.
"""

import Rhino.Geometry as rg
import math

try:
    import scriptcontext as sc
    _CAN_ADD_TO_DOC = True
except Exception:
    _CAN_ADD_TO_DOC = False


ALLOWED_PROFILES = ("linear", "ease_in", "ease_out", "s_curve")
WOBBLE_A, WOBBLE_B = 0.03, 0.015


# ---------------------------------------------------------------
# VALIDATION
# ---------------------------------------------------------------

def _validate(level_count, interior_level_count, site_radius,
              crater_rim_radius, central_floor_radius, crater_depth,
              interior_depth, terrace_tread_depth, road_width,
              edge_clearance, turnaround_radius, max_ramp_grade,
              grade_tolerance, dwell_turn_fraction, wobble,
              radial_profile, residential_depth):
    errs = []
    if level_count < 2:
        errs.append("level_count must be >= 2")
    if interior_level_count < 2:
        errs.append("interior_level_count must be >= 2")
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
        errs.append("dwell_turn_fraction must be strictly between 0 and 1 "
                     "(0 produces coincident landing points; 1 risks a "
                     "closed loop inside an open path)")
    if not (0.0 <= wobble <= 1.0):
        errs.append("wobble must be in [0, 1]")
    if radial_profile not in ALLOWED_PROFILES:
        errs.append("radial_profile must be one of %s" % (ALLOWED_PROFILES,))
    if residential_depth < 0:
        errs.append("residential_depth must be >= 0")
    if errs:
        raise ValueError("Old Man River generator input error(s): " + "; ".join(errs))


# ---------------------------------------------------------------
# RADIAL PROFILE
# ---------------------------------------------------------------

def radius_factor(t, profile):
    if profile == "linear":
        return 1.0 - t
    elif profile == "ease_in":
        return (1.0 - t) ** 2
    elif profile == "ease_out":
        return 1.0 - t ** 2
    else:
        smooth = t * t * (3 - 2 * t)
        return 1.0 - smooth


def compute_level_radii(low_radius, high_radius, level_count,
                         tread_depth, radial_profile):
    n_intervals = level_count - 1
    total_run = abs(low_radius - high_radius)
    min_required = n_intervals * tread_depth
    if total_run < min_required - 1e-9:
        raise ValueError(
            "radial run %.3f cannot fit %d intervals at tread_depth %.3f "
            "(needs >= %.3f)." % (total_run, n_intervals, tread_depth, min_required)
        )
    extra_total = total_run - min_required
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
# FIXED-PHASE WOBBLE FIELD
# ---------------------------------------------------------------

class WobbleField(object):
    def __init__(self, wobble, phase3=0.0, phase7=1.3):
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
# PERIODIC RING CURVE
# ---------------------------------------------------------------

def make_ring_curve(center_pt, radius, height, field, n=96):
    pts = []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        r = radius * field.factor(ang)
        x = center_pt.X + r * math.cos(ang)
        y = center_pt.Y + r * math.sin(ang)
        pts.append(rg.Point3d(x, y, center_pt.Z + height))

    crv = rg.Curve.CreateInterpolatedCurve(pts, 3, rg.CurveKnotStyle.ChordPeriodic)
    if crv is None or not crv.IsClosed:
        raise RuntimeError(
            "Failed to construct a periodic terrace ring at radius=%.3f, "
            "height=%.3f" % (radius, height)
        )
    return crv


# ---------------------------------------------------------------
# ACTUAL-BOUNDARY LOOKUP -- radial line/curve intersection. Replaces
# the v7 ClosestPoint-based lookup, which minimized Euclidean
# distance and did not actually constrain the result to the query
# angle. Raises on lookup failure instead of silently returning the
# analytic guess.
# ---------------------------------------------------------------

def actual_radius_on_ray(ring_curve, center_pt, height, ang, nominal_guess, tol=0.01):
    origin = rg.Point3d(center_pt.X, center_pt.Y, center_pt.Z + height)
    direction = rg.Vector3d(math.cos(ang), math.sin(ang), 0.0)
    far = rg.Point3d(origin.X + direction.X * 1e6,
                      origin.Y + direction.Y * 1e6,
                      origin.Z)
    line = rg.Line(origin, far)

    hits = rg.Intersect.Intersection.CurveLine(ring_curve, line, tol, tol)
    candidates = []
    if hits:
        for hit in hits:
            if not hit.IsPoint:
                continue
            p = hit.PointA
            radial = rg.Vector3d(p.X - origin.X, p.Y - origin.Y, p.Z - origin.Z)
            if (radial.X * direction.X + radial.Y * direction.Y) <= 0.0:
                continue  # reject the back half of the infinite line
            r = math.sqrt(radial.X * radial.X + radial.Y * radial.Y)
            candidates.append(r)

    if not candidates:
        raise RuntimeError(
            "Radial line did not intersect terrace boundary at angle=%.6f "
            "(nominal guess=%.3f). This is a real verification failure, "
            "not silently approximated." % (ang, nominal_guess)
        )

    return min(candidates, key=lambda r: abs(r - nominal_guess))


# ---------------------------------------------------------------
# ONE RADIAL DOMAIN
# ---------------------------------------------------------------

def build_terrace_domain(center_pt, level_radii, z_low, z_high,
                          terrace_tread_depth, field,
                          skip_first_tread=False, skip_last_tread=False):
    level_count = len(level_radii)
    shrinking = level_radii[0] > level_radii[-1]

    tread_srfs = []
    riser_srfs = []
    rings = []  # (outer_curve, outer_r, z, inner_curve, inner_r)

    for i in range(level_count):
        t = float(i) / float(level_count - 1)
        z = z_low + t * (z_high - z_low)
        outer_r = level_radii[i]
        inner_r = max(outer_r - terrace_tread_depth, 0.0) if shrinking \
            else outer_r + terrace_tread_depth

        outer_crv = make_ring_curve(center_pt, outer_r, z, field)
        inner_crv = make_ring_curve(center_pt, inner_r, z, field)
        rings.append((outer_crv, outer_r, z, inner_crv, inner_r))

        is_first = (i == 0)
        is_last = (i == level_count - 1)
        draw_tread = not ((is_first and skip_first_tread) or (is_last and skip_last_tread))

        if draw_tread:
            tread = rg.Brep.CreateFromLoft(
                [outer_crv, inner_crv], rg.Point3d.Unset, rg.Point3d.Unset,
                rg.LoftType.Straight, False
            )
            if not tread or len(tread) != 1 or not tread[0].IsValid:
                raise RuntimeError("Tread loft failed or invalid at level %d" % i)
            tread_srfs.append(tread[0])

        if i < level_count - 1:
            next_z = z_low + (float(i + 1) / float(level_count - 1)) * (z_high - z_low)
            outer_next_crv = make_ring_curve(center_pt, level_radii[i + 1], next_z, field)
            riser = rg.Brep.CreateFromLoft(
                [inner_crv, outer_next_crv], rg.Point3d.Unset, rg.Point3d.Unset,
                rg.LoftType.Straight, False
            )
            if not riser or len(riser) != 1 or not riser[0].IsValid:
                raise RuntimeError("Riser loft failed or invalid at level %d" % i)
            riser_srfs.append(riser[0])

    return tread_srfs, riser_srfs, rings


def build_central_floor(center_pt, central_floor_radius, z, field):
    if central_floor_radius <= 0.0:
        return None
    ring = make_ring_curve(center_pt, central_floor_radius, z, field)
    disc = rg.Brep.CreatePlanarBreps([ring], 0.01)
    if not disc:
        raise RuntimeError("Central floor disc construction failed")
    return disc


# ---------------------------------------------------------------
# RESIDENTIAL MASSING
# ---------------------------------------------------------------

def build_residential_massing(riser_srfs, residential_depth, center_pt, tol=0.01):
    blocks = []
    if residential_depth <= 0.0:
        return blocks
    for idx, srf in enumerate(riser_srfs):
        face = srf.Faces[0]
        u_mid = 0.5 * (face.Domain(0).Min + face.Domain(0).Max)
        v_mid = 0.5 * (face.Domain(1).Min + face.Domain(1).Max)
        pt = face.PointAt(u_mid, v_mid)
        normal = face.NormalAt(u_mid, v_mid)
        if face.OrientationIsReversed:
            normal = -normal

        radial = rg.Vector3d(pt.X - center_pt.X, pt.Y - center_pt.Y, 0.0)
        sign = -1.0
        if radial.Length > 1e-6:
            radial.Unitize()
            sign = -1.0 if (normal * radial) >= 0.0 else 1.0

        block = rg.Brep.CreateFromOffsetFace(
            face, sign * residential_depth, tol, False, True
        )
        if block is None or not block.IsValid:
            raise RuntimeError(
                "Residential massing offset failed or self-intersected on "
                "riser %d (depth=%.2f). Note: IsValid confirms mesh/Brep "
                "validity, not absence of collision with adjacent levels."
                % (idx, residential_depth)
            )
        blocks.append(block)
    return blocks


# ---------------------------------------------------------------
# GRADE CHECK
# ---------------------------------------------------------------

def _sample_params(crv, spacing):
    if spacing <= 0:
        raise ValueError("sampling spacing must be > 0")
    params = list(crv.DivideByLength(spacing, True) or [])
    domain = crv.Domain
    if domain.Min not in params:
        params.insert(0, domain.Min)
    if domain.Max not in params:
        params.append(domain.Max)
    return params


def _max_grade_on_curve(crv, spacing=0.5):
    maximum = 0.0
    for t in _sample_params(crv, spacing):
        tangent = crv.TangentAt(t)
        horizontal = math.sqrt(tangent.X * tangent.X + tangent.Y * tangent.Y)
        if horizontal <= 1e-9:
            return float("inf")
        g = abs(tangent.Z) / horizontal
        if g > maximum:
            maximum = g
    return maximum


def _verify_climb_monotonic(crv, z_i, z_ip1, rise, spacing=0.5, z_tol=1e-6):
    lo_z, hi_z = min(z_i, z_ip1) - z_tol, max(z_i, z_ip1) + z_tol
    for t in _sample_params(crv, spacing):
        pt = crv.PointAt(t)
        if pt.Z < lo_z or pt.Z > hi_z:
            raise RuntimeError(
                "Climb curve overshoots its elevation interval: z=%.4f "
                "not in [%.4f, %.4f]" % (pt.Z, lo_z, hi_z)
            )
        tangent = crv.TangentAt(t)
        if tangent.Z * rise < -z_tol:
            raise RuntimeError("Climb curve reverses vertical direction at t=%.4f" % t)


# ---------------------------------------------------------------
# CONTAINMENT
# ---------------------------------------------------------------

def _band_bounds_actual(inner_actual, outer_actual, edge_clearance, road_width):
    half_w = 0.5 * road_width
    lo = inner_actual + edge_clearance + half_w
    hi = outer_actual - edge_clearance - half_w
    return lo, hi


def _check_point_centerline(pt, center_pt, height, outer_ring, outer_nominal,
                             inner_ring, inner_nominal, edge_clearance,
                             road_width, label):
    dx, dy = pt.X - center_pt.X, pt.Y - center_pt.Y
    r = math.sqrt(dx * dx + dy * dy)
    ang = math.atan2(dy, dx)
    outer_actual = actual_radius_on_ray(outer_ring, center_pt, height, ang, outer_nominal)
    inner_actual = actual_radius_on_ray(inner_ring, center_pt, height, ang, inner_nominal)
    lo, hi = _band_bounds_actual(inner_actual, outer_actual, edge_clearance, road_width)
    if not (lo - 1e-6 <= r <= hi + 1e-6):
        raise RuntimeError(
            "%s out of band: r=%.3f allowed=[%.3f, %.3f] at ang=%.3f"
            % (label, r, lo, hi, ang)
        )


def _check_flat_edge_point(pt, center_pt, height, outer_ring, outer_nominal,
                            inner_ring, inner_nominal, edge_clearance, label):
    dx, dy = pt.X - center_pt.X, pt.Y - center_pt.Y
    r = math.sqrt(dx * dx + dy * dy)
    ang = math.atan2(dy, dx)
    outer_actual = actual_radius_on_ray(outer_ring, center_pt, height, ang, outer_nominal)
    inner_actual = actual_radius_on_ray(inner_ring, center_pt, height, ang, inner_nominal)
    lo = inner_actual + edge_clearance
    hi = outer_actual - edge_clearance
    if not (lo - 1e-6 <= r <= hi + 1e-6):
        raise RuntimeError(
            "%s edge out of band: r=%.3f allowed=[%.3f, %.3f] at ang=%.3f"
            % (label, r, lo, hi, ang)
        )


def _check_climb_edge_point(pt, center_pt, z_i, z_ip1, rise,
                             outer_ring_i, outer_nominal_i,
                             outer_ring_ip1, outer_nominal_ip1,
                             inner_ring_i, inner_nominal_i,
                             inner_ring_ip1, inner_nominal_ip1,
                             edge_clearance, label):
    """Climb edge check: recovers this edge point's own progress u from
    its Z, then interpolates the REAL boundary radii (looked up at this
    edge point's own angle) between level i and level i+1 -- the same
    progress-dependent corridor the centerline check uses, rather than
    a fixed mixed band."""
    dx, dy = pt.X - center_pt.X, pt.Y - center_pt.Y
    r = math.sqrt(dx * dx + dy * dy)
    ang = math.atan2(dy, dx)
    u = (pt.Z - z_i) / rise if abs(rise) > 1e-9 else 0.0
    u = min(max(u, 0.0), 1.0)

    outer_a = (1 - u) * actual_radius_on_ray(outer_ring_i, center_pt, z_i, ang, outer_nominal_i) \
        + u * actual_radius_on_ray(outer_ring_ip1, center_pt, z_ip1, ang, outer_nominal_ip1)
    inner_a = (1 - u) * actual_radius_on_ray(inner_ring_i, center_pt, z_i, ang, inner_nominal_i) \
        + u * actual_radius_on_ray(inner_ring_ip1, center_pt, z_ip1, ang, inner_nominal_ip1)

    lo = inner_a + edge_clearance
    hi = outer_a - edge_clearance
    if not (lo - 1e-6 <= r <= hi + 1e-6):
        raise RuntimeError(
            "%s edge out of band at u=%.2f: r=%.3f allowed=[%.3f, %.3f] "
            "at ang=%.3f" % (label, u, r, lo, hi, ang)
        )


# ---------------------------------------------------------------
# SWITCHBACK PATH + PER-SEGMENT RIBBON CONSTRUCTION
# ---------------------------------------------------------------

def build_switchback_and_ribbon(center_pt, ext_rings, terrace_tread_depth,
                                 max_ramp_grade, grade_tolerance, road_width,
                                 edge_clearance, turnaround_radius,
                                 dwell_turn_fraction, field, mesh_spacing=0.5,
                                 join_tol=0.01):

    def road_r_at(nominal_r, ang):
        boundary = nominal_r * field.factor(ang)
        return max(boundary - edge_clearance - 0.5 * road_width, 0.0)

    def edge_points_for(crv):
        pts = []
        for t in _sample_params(crv, mesh_spacing):
            pt = crv.PointAt(t)
            tangent = crv.TangentAt(t)
            horiz = rg.Vector3d(tangent.X, tangent.Y, 0.0)
            if horiz.Length < 1e-9:
                horiz = rg.Vector3d(1, 0, 0)
            horiz.Unitize()
            normal = rg.Vector3d(-horiz.Y, horiz.X, 0.0)
            left_pt = pt - normal * (road_width * 0.5)
            right_pt = pt + normal * (road_width * 0.5)
            pts.append((left_pt, right_pt))
        return pts

    segments = []
    climb_curves = []
    all_left_pts = []
    all_right_pts = []

    def accumulate(left_pt, right_pt):
        if all_left_pts and left_pt.DistanceTo(all_left_pts[-1]) < 1e-9:
            return
        all_left_pts.append(left_pt)
        all_right_pts.append(right_pt)

    current_ang = 0.0
    current_z = ext_rings[0][2]
    current_r = road_r_at(ext_rings[0][1], current_ang)

    n_levels = len(ext_rings)

    for i in range(n_levels - 1):
        outer_ring_i, nominal_r_i, z_i, inner_ring_i, inner_r_i = ext_rings[i]
        outer_ring_ip1, nominal_r_ip1, z_ip1, inner_ring_ip1, inner_r_ip1 = ext_rings[i + 1]
        rise = z_ip1 - z_i
        direction = 1.0 if (i % 2 == 0) else -1.0

        min_run = rise / max_ramp_grade
        end_ang_estimate = current_ang + direction * (min_run / max(current_r, 1e-6))
        end_r = road_r_at(nominal_r_ip1, end_ang_estimate)
        avg_r = 0.5 * (current_r + end_r)
        sweep_ang = min_run / max(avg_r, 1e-6)
        end_ang = current_ang + direction * sweep_ang
        end_r = road_r_at(nominal_r_ip1, end_ang)

        start_r = current_r
        climb_pts = []
        climb_steps = 24
        for s in range(climb_steps + 1):
            u = float(s) / climb_steps
            ang = current_ang + direction * u * sweep_ang
            z = z_i + u * rise
            r = start_r + u * (end_r - start_r)
            climb_pts.append(rg.Point3d(
                center_pt.X + r * math.cos(ang),
                center_pt.Y + r * math.sin(ang),
                z
            ))
        climb_crv = rg.Curve.CreateInterpolatedCurve(climb_pts, 3)
        if climb_crv is None:
            raise RuntimeError("Climb curve fit failed at level %d" % i)

        _verify_climb_monotonic(climb_crv, z_i, z_ip1, rise)

        for t in _sample_params(climb_crv, mesh_spacing):
            pt = climb_crv.PointAt(t)
            u = (pt.Z - z_i) / rise if abs(rise) > 1e-9 else 0.0
            u = min(max(u, 0.0), 1.0)
            dx, dy = pt.X - center_pt.X, pt.Y - center_pt.Y
            ang = math.atan2(dy, dx)
            outer_a = (1 - u) * actual_radius_on_ray(outer_ring_i, center_pt, z_i, ang, nominal_r_i) \
                + u * actual_radius_on_ray(outer_ring_ip1, center_pt, z_ip1, ang, nominal_r_ip1)
            inner_a = (1 - u) * actual_radius_on_ray(inner_ring_i, center_pt, z_i, ang, inner_r_i) \
                + u * actual_radius_on_ray(inner_ring_ip1, center_pt, z_ip1, ang, inner_r_ip1)
            r = math.sqrt(dx * dx + dy * dy)
            lo, hi = _band_bounds_actual(inner_a, outer_a, edge_clearance, road_width)
            if not (lo - 1e-6 <= r <= hi + 1e-6):
                raise RuntimeError(
                    "climb level %d out of band at u=%.2f: r=%.3f "
                    "allowed=[%.3f, %.3f]" % (i, u, r, lo, hi)
                )

        # dedicated climb-edge verification against the same
        # progress-interpolated corridor as the centerline
        for left_pt, right_pt in edge_points_for(climb_crv):
            _check_climb_edge_point(
                left_pt, center_pt, z_i, z_ip1, rise,
                outer_ring_i, nominal_r_i, outer_ring_ip1, nominal_r_ip1,
                inner_ring_i, inner_r_i, inner_ring_ip1, inner_r_ip1,
                edge_clearance, "climb level %d" % i
            )
            _check_climb_edge_point(
                right_pt, center_pt, z_i, z_ip1, rise,
                outer_ring_i, nominal_r_i, outer_ring_ip1, nominal_r_ip1,
                inner_ring_i, inner_r_i, inner_ring_ip1, inner_r_ip1,
                edge_clearance, "climb level %d" % i
            )
            accumulate(left_pt, right_pt)

        segments.append(climb_crv)
        climb_curves.append(climb_crv)

        current_ang = end_ang
        current_r = end_r
        current_z = z_ip1

        dwell_ang = 2.0 * math.pi * dwell_turn_fraction
        landing_pts = []
        dwell_steps = 12
        for s in range(dwell_steps + 1):
            u = float(s) / dwell_steps
            ang = current_ang + direction * u * dwell_ang
            r = road_r_at(nominal_r_ip1, ang)
            landing_pts.append(rg.Point3d(
                center_pt.X + r * math.cos(ang),
                center_pt.Y + r * math.sin(ang),
                current_z
            ))
        landing_crv = rg.Curve.CreateInterpolatedCurve(landing_pts, 3)
        if landing_crv is None:
            raise RuntimeError("Landing curve fit failed at level %d" % (i + 1))

        for t in _sample_params(landing_crv, mesh_spacing):
            _check_point_centerline(
                landing_crv.PointAt(t), center_pt, z_ip1, outer_ring_ip1,
                nominal_r_ip1, inner_ring_ip1, inner_r_ip1, edge_clearance,
                road_width, "landing level %d" % (i + 1)
            )
        for left_pt, right_pt in edge_points_for(landing_crv):
            _check_flat_edge_point(left_pt, center_pt, z_ip1, outer_ring_ip1,
                                    nominal_r_ip1, inner_ring_ip1, inner_r_ip1,
                                    edge_clearance, "landing level %d left" % (i + 1))
            _check_flat_edge_point(right_pt, center_pt, z_ip1, outer_ring_ip1,
                                    nominal_r_ip1, inner_ring_ip1, inner_r_ip1,
                                    edge_clearance, "landing level %d right" % (i + 1))
            accumulate(left_pt, right_pt)

        segments.append(landing_crv)

        current_ang = current_ang + direction * dwell_ang
        current_r = road_r_at(nominal_r_ip1, current_ang)

        if i < n_levels - 2:
            P = rg.Point3d(
                center_pt.X + current_r * math.cos(current_ang),
                center_pt.Y + current_r * math.sin(current_ang),
                current_z
            )
            tangential = rg.Vector3d(-math.sin(current_ang), math.cos(current_ang), 0.0)
            tangential.Unitize()
            t_in = tangential * direction
            radial_hat = rg.Vector3d(math.cos(current_ang), math.sin(current_ang), 0.0)
            end_pt = P - radial_hat * (2.0 * turnaround_radius)

            arc = rg.Arc(P, t_in, end_pt)
            if not arc.IsValid:
                raise RuntimeError(
                    "Turnaround arc invalid at level %d (turnaround_radius=%.2f)"
                    % (i + 1, turnaround_radius)
                )
            turn_crv = arc.ToNurbsCurve()
            if turn_crv is None:
                raise RuntimeError("Turnaround curve conversion failed at level %d" % (i + 1))

            for t in _sample_params(turn_crv, mesh_spacing):
                _check_point_centerline(
                    turn_crv.PointAt(t), center_pt, current_z, outer_ring_ip1,
                    nominal_r_ip1, inner_ring_ip1, inner_r_ip1, edge_clearance,
                    road_width, "turnaround level %d" % (i + 1)
                )
            for left_pt, right_pt in edge_points_for(turn_crv):
                _check_flat_edge_point(left_pt, center_pt, current_z, outer_ring_ip1,
                                        nominal_r_ip1, inner_ring_ip1, inner_r_ip1,
                                        edge_clearance, "turnaround level %d left" % (i + 1))
                _check_flat_edge_point(right_pt, center_pt, current_z, outer_ring_ip1,
                                        nominal_r_ip1, inner_ring_ip1, inner_r_ip1,
                                        edge_clearance, "turnaround level %d right" % (i + 1))
                accumulate(left_pt, right_pt)

            segments.append(turn_crv)
            current_r = current_r - 2.0 * turnaround_radius

    for k in range(len(segments) - 1):
        gap = segments[k].PointAtEnd.DistanceTo(segments[k + 1].PointAtStart)
        if gap > join_tol:
            raise RuntimeError(
                "Ramp discontinuity between segments %d and %d: gap=%.4f"
                % (k, k + 1, gap)
            )

    joined = rg.Curve.JoinCurves(segments, join_tol)
    if not joined or len(joined) != 1:
        raise RuntimeError(
            "Expected exactly one connected ramp path; JoinCurves returned %d"
            % (0 if not joined else len(joined))
        )
    path = joined[0]

    max_observed_grade = 0.0
    for c in climb_curves:
        g = _max_grade_on_curve(c)
        if g > max_observed_grade:
            max_observed_grade = g
    if max_observed_grade > max_ramp_grade + grade_tolerance:
        raise RuntimeError(
            "Ramp exceeds max_ramp_grade: observed=%.4f limit=%.4f (+tol %.4f)"
            % (max_observed_grade, max_ramp_grade, grade_tolerance)
        )

    mesh = rg.Mesh()
    for left, right in zip(all_left_pts, all_right_pts):
        mesh.Vertices.Add(left)
        mesh.Vertices.Add(right)
    for i in range(len(all_left_pts) - 1):
        a = 2 * i
        b = a + 1
        c = a + 3
        d = a + 2
        mesh.Faces.AddFace(a, b, c, d)
    if mesh.Faces.Count == 0:
        raise RuntimeError("Ribbon mesh construction produced no faces")
    mesh.Normals.ComputeNormals()
    mesh.Compact()
    if not mesh.IsValid:
        raise RuntimeError("Ribbon mesh is invalid after construction")

    return path, max_observed_grade, mesh


# ---------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------

def run(center_pt=None, site_radius=None, crater_rim_radius=None,
        central_floor_radius=None, crater_depth=None, interior_depth=None,
        level_count=None, interior_level_count=None, terrace_tread_depth=None,
        residential_depth=None, road_width=None, edge_clearance=None,
        turnaround_radius=None, max_ramp_grade=None, grade_tolerance=None,
        dwell_turn_fraction=None, radial_profile=None, wobble=None,
        mesh_spacing=None):

    if center_pt is None: center_pt = rg.Point3d.Origin
    if site_radius is None: site_radius = 800.0
    if crater_rim_radius is None: crater_rim_radius = 300.0
    if central_floor_radius is None: central_floor_radius = 150.0
    if crater_depth is None: crater_depth = 60.0
    if interior_depth is None: interior_depth = 25.0
    if level_count is None: level_count = 24
    if interior_level_count is None: interior_level_count = 12
    if terrace_tread_depth is None: terrace_tread_depth = 12.0
    if residential_depth is None: residential_depth = 20.0
    if road_width is None: road_width = 6.0
    if edge_clearance is None: edge_clearance = 1.5
    if turnaround_radius is None: turnaround_radius = 1.0
    if max_ramp_grade is None: max_ramp_grade = 0.08
    if grade_tolerance is None: grade_tolerance = 0.01
    if dwell_turn_fraction is None: dwell_turn_fraction = 0.25
    if radial_profile is None: radial_profile = "s_curve"
    if wobble is None: wobble = 0.15
    if mesh_spacing is None: mesh_spacing = 0.5

    _validate(level_count, interior_level_count, site_radius,
              crater_rim_radius, central_floor_radius, crater_depth,
              interior_depth, terrace_tread_depth, road_width,
              edge_clearance, turnaround_radius, max_ramp_grade,
              grade_tolerance, dwell_turn_fraction, wobble,
              radial_profile, residential_depth)

    field = WobbleField(wobble)

    ext_radii = compute_level_radii(
        site_radius, crater_rim_radius, level_count,
        terrace_tread_depth, radial_profile
    )
    ext_tread_srfs, ext_riser_srfs, ext_rings = build_terrace_domain(
        center_pt, ext_radii, 0.0, crater_depth,
        terrace_tread_depth, field,
        skip_first_tread=False, skip_last_tread=False
    )

    central_floor_z = crater_depth - interior_depth
    int_radii = compute_level_radii(
        crater_rim_radius, central_floor_radius, interior_level_count,
        terrace_tread_depth, radial_profile
    )
    int_tread_srfs, int_riser_srfs, int_rings = build_terrace_domain(
        center_pt, int_radii, crater_depth, central_floor_z,
        terrace_tread_depth, field,
        skip_first_tread=True, skip_last_tread=True
    )

    central_floor_srf = build_central_floor(
        center_pt, central_floor_radius, central_floor_z, field
    )

    residential_massing = build_residential_massing(
        ext_riser_srfs, residential_depth, center_pt
    )

    ramp_path, max_observed_grade, ramp_mesh = build_switchback_and_ribbon(
        center_pt, ext_rings, terrace_tread_depth, max_ramp_grade,
        grade_tolerance, road_width, edge_clearance, turnaround_radius,
        dwell_turn_fraction, field, mesh_spacing=mesh_spacing
    )

    return (ext_tread_srfs, ext_riser_srfs, int_tread_srfs, int_riser_srfs,
            central_floor_srf, residential_massing, ramp_mesh, ramp_path,
            max_observed_grade)


# =================================================================
# STANDALONE EXECUTION
# =================================================================

if __name__ == "__main__" and _CAN_ADD_TO_DOC:
    (ext_tread_srfs, ext_riser_srfs, int_tread_srfs, int_riser_srfs,
     central_floor_srf, residential_massing, ramp_mesh, ramp_path,
     max_observed_grade) = run()

    for b in ext_tread_srfs + ext_riser_srfs + int_tread_srfs + int_riser_srfs:
        sc.doc.Objects.AddBrep(b)
    if central_floor_srf:
        for b in central_floor_srf:
            sc.doc.Objects.AddBrep(b)
    for b in residential_massing:
        sc.doc.Objects.AddBrep(b)
    if ramp_mesh:
        sc.doc.Objects.AddMesh(ramp_mesh)
    if ramp_path:
        sc.doc.Objects.AddCurve(ramp_path)

    print("max observed climb grade: %.4f" % max_observed_grade)
    sc.doc.Views.Redraw()


# =================================================================
# NOTES -- still open (unchanged from v7 assessment: this patch was
# scoped to the three specific verification defects raised, not a
# fresh sweep for new gaps)
# =================================================================
# 1. Dome: still not modeled; still an independent system.
# 2. Turnarounds are G1 at their start point only, not their far end.
# 3. Interior domain has no circulation of its own.
# 4. The ramp mesh is reference/diagnostic geometry: not boolean-cut
#    into the tread/riser mass.
# 5. residential_massing is a uniform-depth offset -- massing only.
#    IsValid confirms mesh/Brep validity, not absence of collision
#    with adjacent levels or other massing blocks.
# 6. Mesh.IsValid establishes valid mesh topology, not absence of
#    self-intersection at turn patches or kink transitions -- left as
#    an open visual/geometry-QA item for the Rhino pass, not a
#    centerline blocker.
# =================================================================
