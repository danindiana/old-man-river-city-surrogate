"""Unit tests for surrogate.geometry math, validation, ray-casts, and guards."""

import math

import pytest

from surrogate import geometry as geo


def _call_validate(preset):
    geo.validate(
        preset["level_count"], preset["interior_level_count"],
        preset["site_radius"], preset["crater_rim_radius"],
        preset["central_floor_radius"], preset["crater_depth"],
        preset["interior_depth"], preset["terrace_tread_depth"],
        preset["road_width"], preset["edge_clearance"],
        preset["turnaround_radius"], preset["max_ramp_grade"],
        preset["grade_tolerance"], preset["dwell_turn_fraction"],
        preset["wobble"], preset["radial_profile"],
        preset["residential_depth"],
    )


def test_suggested_ring_n_bounds_and_validation():
    assert geo.suggested_ring_n(0.0) == 96
    assert geo.suggested_ring_n(-5.0) == 96

    radius = 804.672
    target = 0.001
    n = geo.suggested_ring_n(radius, target_sagitta=target)
    assert n > 96
    sagitta = radius * (1.0 - math.cos(math.pi / n))
    assert sagitta <= target

    with pytest.raises(ValueError, match="target_sagitta"):
        geo.suggested_ring_n(100.0, target_sagitta=0.0)
    with pytest.raises(ValueError, match="target_sagitta"):
        geo.suggested_ring_n(100.0, target_sagitta=-1.0)
    with pytest.raises(ValueError, match="min_n"):
        geo.suggested_ring_n(100.0, min_n=2)
    with pytest.raises(ValueError, match="radius"):
        geo.suggested_ring_n(float("nan"))


def test_validate_passes_fuller_preset(fuller_preset):
    _call_validate(fuller_preset)


@pytest.mark.parametrize(
    "field,value,match",
    [
        ("level_count", 1, "level_count"),
        ("level_count", True, "level_count"),
        ("level_count", 5.5, "level_count"),
        ("interior_level_count", 1, "interior_level_count"),
        ("site_radius", float("nan"), "non-finite"),
        ("crater_depth", float("inf"), "non-finite"),
        ("wobble", float("-inf"), "non-finite"),
        ("road_width", True, "non-finite"),
        ("site_radius", 200.0, "site_radius > crater_rim_radius"),
        ("central_floor_radius", -1.0, "central_floor_radius"),
        ("central_floor_radius", 500.0, "central_floor_radius must be < crater_rim_radius"),
        ("crater_depth", 0.0, "crater_depth"),
        ("interior_depth", 0.0, "interior_depth"),
        ("interior_depth", 200.0, "exceeds crater_depth"),
        ("terrace_tread_depth", 0.0, "terrace_tread_depth"),
        ("road_width", 0.0, "road_width"),
        ("edge_clearance", -0.1, "edge_clearance"),
        ("turnaround_radius", 0.0, "turnaround_radius"),
        ("turnaround_radius", 1.5, "turnaround does not fit"),
        ("max_ramp_grade", 0.0, "max_ramp_grade"),
        ("grade_tolerance", -0.01, "grade_tolerance"),
        ("dwell_turn_fraction", 0.0, "dwell_turn_fraction"),
        ("dwell_turn_fraction", 1.0, "dwell_turn_fraction"),
        ("wobble", -0.1, "wobble"),
        ("wobble", 1.1, "wobble"),
        ("radial_profile", "cubic", "radial_profile"),
        ("residential_depth", -1.0, "residential_depth"),
    ],
)
def test_validate_rejects_invalid_inputs(fuller_preset, field, value, match):
    bad = dict(fuller_preset)
    bad[field] = value
    with pytest.raises(ValueError, match=match):
        _call_validate(bad)


def test_validate_wobble_scaled_turnaround_limit(fuller_preset):
    # Nominal tread margin is 8 - 4 - 2 = 2.0 -> 2*r = 1.9 fits nominally,
    # but at wobble=1.0 min_field_factor = 0.955 -> usable = 8*0.955 - 6 = 1.64 < 1.9.
    bad = dict(fuller_preset)
    bad["wobble"] = 1.0
    bad["turnaround_radius"] = 0.95
    with pytest.raises(ValueError, match="worst-case wobble-scaled"):
        _call_validate(bad)


def test_radius_factor_profiles_and_unknown():
    for profile in geo.ALLOWED_PROFILES:
        assert geo.radius_factor(0.0, profile) == pytest.approx(1.0)
        assert geo.radius_factor(1.0, profile) == pytest.approx(0.0)
        mid = geo.radius_factor(0.5, profile)
        assert 0.0 < mid < 1.0
    assert geo.radius_factor(0.5, "linear") == pytest.approx(0.5)
    assert geo.radius_factor(0.5, "ease_in") == pytest.approx(0.25)
    assert geo.radius_factor(0.5, "ease_out") == pytest.approx(0.75)
    assert geo.radius_factor(0.5, "s_curve") == pytest.approx(0.5)

    with pytest.raises(ValueError, match="radial_profile"):
        geo.radius_factor(0.5, "unknown")


def test_compute_level_radii_shrinking_and_expanding():
    for profile in geo.ALLOWED_PROFILES:
        radii = geo.compute_level_radii(200.0, 100.0, 6, 10.0, profile)
        assert len(radii) == 6
        assert radii[0] == pytest.approx(200.0)
        assert radii[-1] == pytest.approx(100.0)
        for i in range(len(radii) - 1):
            assert radii[i] - radii[i + 1] >= 10.0 - 1e-9

    expanding = geo.compute_level_radii(50.0, 150.0, 6, 10.0, "linear")
    assert expanding == pytest.approx([50.0, 70.0, 90.0, 110.0, 130.0, 150.0])

    with pytest.raises(ValueError, match="cannot fit"):
        geo.compute_level_radii(100.0, 90.0, 5, 10.0, "linear")
    with pytest.raises(ValueError, match="level_count"):
        geo.compute_level_radii(100.0, 50.0, 1, 10.0, "linear")
    with pytest.raises(ValueError, match="tread_depth"):
        geo.compute_level_radii(100.0, 50.0, 4, -1.0, "linear")
    with pytest.raises(ValueError, match="finite"):
        geo.compute_level_radii(float("nan"), 50.0, 4, 5.0, "linear")


def test_wobble_field_properties():
    flat = geo.WobbleField(0.0)
    assert flat.factor(0.0) == 1.0
    assert flat.factor(1.234) == 1.0

    w = geo.WobbleField(0.5)
    max_dev = 0.5 * (geo.WOBBLE_A + geo.WOBBLE_B)
    for k in range(36):
        ang = 2.0 * math.pi * k / 36.0
        f = w.factor(ang)
        assert 1.0 - max_dev - 1e-12 <= f <= 1.0 + max_dev + 1e-12
    assert w.factor(0.7) == pytest.approx(w.factor(0.7 + 2.0 * math.pi))

    with pytest.raises(ValueError, match="finite"):
        geo.WobbleField(float("nan"))


def test_ring_points_and_actual_radius_on_ray():
    field = geo.WobbleField(0.15)
    center = (10.0, -20.0, 5.0)
    n = geo.suggested_ring_n(100.0)
    ring = geo.ring_points(center, 100.0, 12.0, field, n=n)
    assert len(ring) == n
    assert all(p[2] == pytest.approx(17.0) for p in ring)

    for ang in (0.0, 0.5, math.pi, -1.2):
        expected = 100.0 * field.factor(ang)
        got = geo.actual_radius_on_ray(ring, center, ang, 100.0)
        assert got == pytest.approx(expected, abs=0.005)

    # Ring entirely offset away from center -> backward ray should miss
    shifted_ring = geo.ring_points((500.0, 0.0, 0.0), 10.0, 0.0, geo.WobbleField(0.0), n=32)
    with pytest.raises(RuntimeError, match="did not intersect"):
        geo.actual_radius_on_ray(shifted_ring, (0.0, 0.0, 0.0), math.pi, 10.0)

    with pytest.raises(ValueError, match="at least 3"):
        geo.actual_radius_on_ray([(1, 0, 0), (0, 1, 0)], (0, 0, 0), 0.0, 1.0)
    with pytest.raises(ValueError, match="n must be"):
        geo.ring_points(center, 10.0, 0.0, field, n=2)
    with pytest.raises(ValueError, match="radius must be"):
        geo.ring_points(center, -1.0, 0.0, field, n=16)


def test_containment_checks_flat_and_climb_with_z_offset():
    field = geo.WobbleField(0.0)
    center = (5.0, -3.0, 20.0)
    n = 360
    outer_0 = geo.ring_points(center, 100.0, 0.0, field, n=n)
    inner_0 = geo.ring_points(center, 90.0, 0.0, field, n=n)
    outer_1 = geo.ring_points(center, 90.0, 4.0, field, n=n)
    inner_1 = geo.ring_points(center, 80.0, 4.0, field, n=n)

    # Flat centerline at r=95 (band is [93, 97] with edge_clearance=1, road_width=4)
    geo.check_point_centerline(
        (center[0] + 95.0, center[1], center[2]),
        center, outer_0, 100.0, inner_0, 90.0, 1.0, 4.0, "flat",
    )
    with pytest.raises(RuntimeError, match="out of band"):
        geo.check_point_centerline(
            (center[0] + 98.5, center[1], center[2]),
            center, outer_0, 100.0, inner_0, 90.0, 1.0, 4.0, "flat",
        )

    # Flat edge at r=98.5 is within [91, 99]
    geo.check_flat_edge_point(
        (center[0] + 98.5, center[1], center[2]),
        center, outer_0, 100.0, inner_0, 90.0, 1.0, "edge",
    )
    with pytest.raises(RuntimeError, match="edge out of band"):
        geo.check_flat_edge_point(
            (center[0] + 99.5, center[1], center[2]),
            center, outer_0, 100.0, inner_0, 90.0, 1.0, "edge",
        )

    # Mid-climb (u=0.5 -> world z = 22.0): outer_a=95, inner_a=85 -> centerline band [88, 92]
    geo.check_climb_centerline_point(
        (center[0] + 90.0, center[1], center[2] + 2.0),
        center, 0.0, 4.0, 4.0,
        outer_0, 100.0, outer_1, 90.0, inner_0, 90.0, inner_1, 80.0,
        1.0, 4.0, "climb",
    )
    geo.check_climb_edge_point(
        (center[0] + 93.0, center[1], center[2] + 2.0),
        center, 0.0, 4.0, 4.0,
        outer_0, 100.0, outer_1, 90.0, inner_0, 90.0, inner_1, 80.0,
        1.0, "climb",
    )
    with pytest.raises(RuntimeError, match="out of band"):
        geo.check_climb_centerline_point(
            (center[0] + 94.0, center[1], center[2] + 2.0),
            center, 0.0, 4.0, 4.0,
            outer_0, 100.0, outer_1, 90.0, inner_0, 90.0, inner_1, 80.0,
            1.0, 4.0, "climb",
        )


def test_max_grade_on_polyline_handles_duplicates_and_vertical():
    assert geo.max_grade_on_polyline([]) == 0.0
    assert geo.max_grade_on_polyline([(0, 0, 0)]) == 0.0
    assert geo.max_grade_on_polyline([(0, 0, 0), (10, 0, 0), (10, 0, 0), (20, 0, 1)]) == pytest.approx(0.1)
    assert math.isinf(geo.max_grade_on_polyline([(0, 0, 0), (0, 0, 2)]))


def test_verify_climb_monotonic_dimensional_accuracy():
    # Normal ascending and descending climbs
    geo.verify_climb_monotonic([(0, 0, 0.0), (1, 0, 1.0), (2, 0, 2.0)], 0.0, 2.0, 2.0)
    geo.verify_climb_monotonic([(0, 0, 2.0), (1, 0, 1.0), (2, 0, 0.0)], 2.0, 0.0, -2.0)

    # Overshoot
    with pytest.raises(RuntimeError, match="overshoots"):
        geo.verify_climb_monotonic([(0, 0, 0.0), (1, 0, 2.5)], 0.0, 2.0, 2.0)

    # Small rise with reversal larger than z_tol (regression for (dz * rise) bug)
    with pytest.raises(RuntimeError, match="reverses"):
        geo.verify_climb_monotonic(
            [(0, 0, 0.0), (1, 0, 0.04), (2, 0, 0.01), (3, 0, 0.05)],
            0.0, 0.05, 0.05, z_tol=0.01,
        )

    # Non-finite z
    with pytest.raises(RuntimeError, match="non-finite"):
        geo.verify_climb_monotonic([(0, 0, float("nan"))], 0.0, 1.0, 1.0)
