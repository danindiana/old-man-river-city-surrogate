"""Unit tests for surrogate.terraces and surrogate.residential."""

import math

import pytest

from surrogate import geometry as geo
from surrogate import residential, terraces


def test_iter_terrace_levels_and_errors():
    levels = list(terraces.iter_terrace_levels([100.0, 80.0, 60.0], 0.0, 10.0, 8.0))
    assert levels == [
        (0, 0.0, 100.0, 92.0),
        (1, 5.0, 80.0, 72.0),
        (2, 10.0, 60.0, 52.0),
    ]

    expanding = list(terraces.iter_terrace_levels([60.0, 80.0, 100.0], 0.0, 10.0, 8.0))
    assert expanding[0] == (0, 0.0, 60.0, 68.0)

    with pytest.raises(ValueError, match="at least 2"):
        list(terraces.iter_terrace_levels([100.0], 0.0, 10.0, 8.0))


def test_build_terrace_domain_skip_flags_and_z_offset():
    field = geo.WobbleField(0.1)
    radii = [100.0, 85.0, 70.0, 55.0]
    center = (10.0, 20.0, 30.0)

    treads, risers, rings = terraces.build_terrace_domain(
        center, radii, 0.0, 12.0, 8.0, field,
        skip_first_tread=True, skip_last_tread=True, ring_n=24,
    )
    assert len(rings) == 4
    assert len(treads) == 2
    assert len(risers) == 3
    assert len(terraces.combine(treads)) == 2 * 24
    assert len(terraces.combine(risers)) == 3 * 24

    # All ring vertices reflect center[2] + z
    assert all(p[2] == pytest.approx(30.0) for p in rings[0][0])
    assert all(p[2] == pytest.approx(42.0) for p in rings[-1][0])


def test_build_check_rings_uses_adaptive_resolution():
    field = geo.WobbleField(0.15)
    rings = terraces.build_check_rings((0, 0, 0), [800.0, 400.0], 0.0, 10.0, 8.0, field)
    assert len(rings[0][0]) > 1000
    assert len(rings[0][0]) > len(rings[1][0])


def test_build_central_floor_respects_center_z():
    field = geo.WobbleField(0.0)
    assert terraces.build_central_floor((0, 0, 0), 0.0, 5.0, field) is None
    assert terraces.build_central_floor((0, 0, 0), -1.0, 5.0, field) is None

    center = (5.0, -5.0, 100.0)
    disc = terraces.build_central_floor(center, 25.0, 12.0, field, ring_n=32)
    assert disc is not None
    assert len(disc) == 32
    # Regression test: center vertex AND perimeter must all sit at center[2] + z = 112.0
    for vx, vy, vz in disc.vertices:
        assert vz == pytest.approx(112.0)
        assert math.hypot(vx - center[0], vy - center[1]) <= 25.0 + 1e-9


def test_residential_massing_depth_clamping_and_validation():
    field = geo.WobbleField(0.0)
    center = (0.0, 0.0, 5.0)
    _, _, rings = terraces.build_terrace_domain(
        center, [50.0, 35.0, 20.0], 0.0, 6.0, 8.0, field, ring_n=16,
    )
    riser_pairs = [(rings[i][3], rings[i + 1][0]) for i in range(len(rings) - 1)]

    assert residential.build_residential_massing(riser_pairs, 0.0, center) == []

    blocks = residential.build_residential_massing(riser_pairs, 5.0, center)
    assert len(blocks) == 2
    # Front (16 quads) + back (16 quads) = 32 quads per riser block
    assert all(len(b) == 32 for b in blocks)

    # Regression test: depth exceeding radius clamps at center instead of inverting past it
    clamped = residential.build_residential_massing(riser_pairs, 200.0, center)
    back_verts = clamped[1].vertices[32:]
    for x, y, _ in back_verts:
        assert math.hypot(x - center[0], y - center[1]) == pytest.approx(0.0, abs=1e-9)

    with pytest.raises(ValueError, match="residential_depth"):
        residential.build_residential_massing(riser_pairs, -1.0, center)
    with pytest.raises(ValueError, match="residential_depth"):
        residential.build_residential_massing(riser_pairs, float("nan"), center)
    with pytest.raises(ValueError, match="matching lengths"):
        residential.build_residential_massing([([(1, 0, 0)] * 4, [(2, 0, 0)] * 3)], 2.0, center)
