"""Surrogate for build_switchback_and_ribbon.

Two RhinoCommon-only pieces needed replacing:
  1. Curve.CreateInterpolatedCurve for climb/landing polylines -> the
     already-parametric point lists themselves ARE the polyline
     (v8 fit a NURBS curve through these exact points and then
     resampled it back by arc length; for a switchback ramp at this
     point density the fitted curve and its own generating points
     are visually indistinguishable, so this surrogate skips the
     refit/resample round-trip and works on the generating points
     directly).
  2. rg.Arc(start, tangent, end) for the turnaround -> closed-form.
     Because the turnaround's tangent-at-start is perpendicular to the
     radial direction (by construction: t_in is tangential, radial_hat
     is radial) and the end point sits exactly 2*turnaround_radius
     along -radial_hat from the start, the RhinoCommon three-argument
     Arc constructed from those inputs is necessarily an exact
     semicircle of radius turnaround_radius centered at the midpoint
     of start/end -- not an approximation, a direct consequence of
     the geometry v8 already sets up.
"""

import math

from . import geometry as geo
from .mesh import ribbon_strip


def _road_r_at(nominal_r, ang, field, edge_clearance, road_width):
    boundary = nominal_r * field.factor(ang)
    return max(boundary - edge_clearance - 0.5 * road_width, 0.0)


def _edge_points_for(pts, road_width):
    n = len(pts)
    if n < 2:
        raise ValueError(f"_edge_points_for requires at least 2 points (got {n})")
    out = []
    for i in range(n):
        if i == 0:
            tx, ty = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
        elif i == n - 1:
            tx, ty = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
        else:
            tx, ty = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        hlen = math.hypot(tx, ty)
        hx, hy = (tx / hlen, ty / hlen) if hlen > 1e-9 else (1.0, 0.0)
        nx, ny = -hy, hx
        px, py, pz = pts[i]
        left = (px - nx * road_width * 0.5, py - ny * road_width * 0.5, pz)
        right = (px + nx * road_width * 0.5, py + ny * road_width * 0.5, pz)
        out.append((left, right))
    return out


def build_switchback_and_ribbon(center_pt, ext_rings, max_ramp_grade,
                                grade_tolerance, road_width, edge_clearance,
                                turnaround_radius, dwell_turn_fraction, field,
                                climb_steps=24, dwell_steps=12, turn_steps=12,
                                join_tol=1e-6, surface_z_offset=0.0):
    n_levels = len(ext_rings)
    if n_levels < 2:
        raise ValueError("ext_rings must contain at least 2 levels")
    if max_ramp_grade <= 0.0 or not math.isfinite(max_ramp_grade):
        raise ValueError("max_ramp_grade must be a finite number > 0")
    if road_width <= 0.0 or not math.isfinite(road_width):
        raise ValueError("road_width must be a finite number > 0")
    if climb_steps < 1 or dwell_steps < 1 or turn_steps < 1:
        raise ValueError("climb_steps, dwell_steps, and turn_steps must be >= 1")

    cx, cy, cz = center_pt

    def road_r_at(nominal_r, ang):
        return _road_r_at(nominal_r, ang, field, edge_clearance, road_width)

    segments = []
    climb_segments = []
    all_left, all_right = [], []

    def accumulate(left_pt, right_pt):
        if (
            all_left
            and math.dist(left_pt, all_left[-1]) < 1e-9
            and math.dist(right_pt, all_right[-1]) < 1e-9
        ):
            return
        all_left.append(left_pt)
        all_right.append(right_pt)

    current_ang = 0.0
    current_z = ext_rings[0][2]
    current_r = road_r_at(ext_rings[0][1], current_ang)

    for i in range(n_levels - 1):
        outer_ring_i, nominal_r_i, z_i, inner_ring_i, inner_r_i = ext_rings[i]
        outer_ring_ip1, nominal_r_ip1, z_ip1, inner_ring_ip1, inner_r_ip1 = ext_rings[i + 1]
        rise = z_ip1 - z_i
        direction = 1.0 if (i % 2 == 0) else -1.0

        min_run = abs(rise) / max_ramp_grade
        end_ang_estimate = current_ang + direction * (min_run / max(current_r, 1e-6))
        end_r = road_r_at(nominal_r_ip1, end_ang_estimate)
        avg_r = 0.5 * (current_r + end_r)
        sweep_ang = min_run / max(avg_r, 1e-6)
        end_ang = current_ang + direction * sweep_ang
        end_r = road_r_at(nominal_r_ip1, end_ang)

        start_r = current_r
        climb_pts = []
        for s in range(climb_steps + 1):
            u = float(s) / climb_steps
            ang = current_ang + direction * u * sweep_ang
            z = cz + z_i + u * rise
            r = start_r + u * (end_r - start_r)
            climb_pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang), z))

        geo.verify_climb_monotonic(climb_pts, cz + z_i, cz + z_ip1, rise)

        for pt in climb_pts:
            geo.check_climb_centerline_point(
                pt, center_pt, z_i, z_ip1, rise,
                outer_ring_i, nominal_r_i, outer_ring_ip1, nominal_r_ip1,
                inner_ring_i, inner_r_i, inner_ring_ip1, inner_r_ip1,
                edge_clearance, road_width, "climb level %d" % i,
            )

        for left_pt, right_pt in _edge_points_for(climb_pts, road_width):
            geo.check_climb_edge_point(
                left_pt, center_pt, z_i, z_ip1, rise,
                outer_ring_i, nominal_r_i, outer_ring_ip1, nominal_r_ip1,
                inner_ring_i, inner_r_i, inner_ring_ip1, inner_r_ip1,
                edge_clearance, "climb level %d" % i,
            )
            geo.check_climb_edge_point(
                right_pt, center_pt, z_i, z_ip1, rise,
                outer_ring_i, nominal_r_i, outer_ring_ip1, nominal_r_ip1,
                inner_ring_i, inner_r_i, inner_ring_ip1, inner_r_ip1,
                edge_clearance, "climb level %d" % i,
            )
            accumulate(left_pt, right_pt)

        segments.append(climb_pts)
        climb_segments.append(climb_pts)

        current_ang = end_ang
        current_r = end_r
        current_z = z_ip1
        world_z = cz + current_z

        dwell_ang = 2.0 * math.pi * dwell_turn_fraction
        landing_pts = []
        for s in range(dwell_steps + 1):
            u = float(s) / dwell_steps
            ang = current_ang + direction * u * dwell_ang
            r = road_r_at(nominal_r_ip1, ang)
            landing_pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang), world_z))

        for pt in landing_pts:
            geo.check_point_centerline(
                pt, center_pt, outer_ring_ip1, nominal_r_ip1,
                inner_ring_ip1, inner_r_ip1, edge_clearance,
                road_width, "landing level %d" % (i + 1),
            )
        for left_pt, right_pt in _edge_points_for(landing_pts, road_width):
            geo.check_flat_edge_point(
                left_pt, center_pt, outer_ring_ip1,
                nominal_r_ip1, inner_ring_ip1, inner_r_ip1,
                edge_clearance, "landing level %d left" % (i + 1),
            )
            geo.check_flat_edge_point(
                right_pt, center_pt, outer_ring_ip1,
                nominal_r_ip1, inner_ring_ip1, inner_r_ip1,
                edge_clearance, "landing level %d right" % (i + 1),
            )
            accumulate(left_pt, right_pt)

        segments.append(landing_pts)

        current_ang = current_ang + direction * dwell_ang
        current_r = road_r_at(nominal_r_ip1, current_ang)

        if i < n_levels - 2:
            Px = cx + current_r * math.cos(current_ang)
            Py = cy + current_r * math.sin(current_ang)
            radial_hat = (math.cos(current_ang), math.sin(current_ang))
            end_pt = (
                Px - radial_hat[0] * 2.0 * turnaround_radius,
                Py - radial_hat[1] * 2.0 * turnaround_radius,
            )

            # semicircle: center = midpoint(P, end_pt), radius = turnaround_radius
            Cx = 0.5 * (Px + end_pt[0])
            Cy = 0.5 * (Py + end_pt[1])
            base_ang = math.atan2(Py - Cy, Px - Cx)

            turn_pts = []
            for s in range(turn_steps + 1):
                u = float(s) / turn_steps
                phi = base_ang + direction * math.pi * u
                turn_pts.append((
                    Cx + turnaround_radius * math.cos(phi),
                    Cy + turnaround_radius * math.sin(phi),
                    world_z,
                ))

            for pt in turn_pts:
                geo.check_point_centerline(
                    pt, center_pt, outer_ring_ip1, nominal_r_ip1,
                    inner_ring_ip1, inner_r_ip1, edge_clearance,
                    road_width, "turnaround level %d" % (i + 1),
                )
            for left_pt, right_pt in _edge_points_for(turn_pts, road_width):
                geo.check_flat_edge_point(
                    left_pt, center_pt, outer_ring_ip1,
                    nominal_r_ip1, inner_ring_ip1, inner_r_ip1,
                    edge_clearance, "turnaround level %d left" % (i + 1),
                )
                geo.check_flat_edge_point(
                    right_pt, center_pt, outer_ring_ip1,
                    nominal_r_ip1, inner_ring_ip1, inner_r_ip1,
                    edge_clearance, "turnaround level %d right" % (i + 1),
                )
                accumulate(left_pt, right_pt)

            segments.append(turn_pts)
            current_r = current_r - 2.0 * turnaround_radius

    for k in range(len(segments) - 1):
        gap = math.dist(segments[k][-1], segments[k + 1][0])
        if gap > join_tol:
            raise RuntimeError(
                "Ramp discontinuity between segments %d and %d: gap=%.6f"
                % (k, k + 1, gap)
            )

    path_pts = [segments[0][0]]
    for seg in segments:
        path_pts.extend(seg[1:])

    max_observed_grade = max(
        (geo.max_grade_on_polyline(c) for c in climb_segments), default=0.0
    )
    if max_observed_grade > max_ramp_grade + grade_tolerance:
        raise RuntimeError(
            "Ramp exceeds max_ramp_grade: observed=%.4f limit=%.4f (+tol %.4f)"
            % (max_observed_grade, max_ramp_grade, grade_tolerance)
        )

    if len(all_left) < 2:
        raise RuntimeError("Ribbon mesh construction produced no faces")
    if surface_z_offset != 0.0:
        if (
            isinstance(surface_z_offset, bool)
            or not isinstance(surface_z_offset, (int, float))
            or not math.isfinite(surface_z_offset)
        ):
            raise ValueError("surface_z_offset must be a finite number")
        lift = float(surface_z_offset)
        ribbon_left = [(x, y, z + lift) for x, y, z in all_left]
        ribbon_right = [(x, y, z + lift) for x, y, z in all_right]
    else:
        ribbon_left = all_left
        ribbon_right = all_right
    ribbon_mesh = ribbon_strip(ribbon_left, ribbon_right)

    return path_pts, max_observed_grade, ribbon_mesh
