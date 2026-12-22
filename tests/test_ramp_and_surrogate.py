"""Offline integration tests for surrogate.ramp and run_surrogate."""

import pytest

import run_surrogate
from surrogate import export
from surrogate import geometry as geo
from surrogate import ramp as ramp_mod
from surrogate import terraces


def test_build_switchback_small_domain_and_z_offset():
    field = geo.WobbleField(0.1)
    center = (20.0, -10.0, 50.0)
    radii = geo.compute_level_radii(200.0, 140.0, 4, 12.0, "linear")
    check_rings = terraces.build_check_rings(center, radii, 0.0, 9.0, 12.0, field)

    path_pts, max_grade, ribbon = ramp_mod.build_switchback_and_ribbon(
        center, check_rings,
        max_ramp_grade=0.08, grade_tolerance=0.01,
        road_width=4.0, edge_clearance=1.0,
        turnaround_radius=1.0, dwell_turn_fraction=0.2,
        field=field,
    )
    assert len(path_pts) > 50
    assert 0.0 < max_grade <= 0.09
    assert len(ribbon) > 50
    # Path and ribbon elevations must match center[2] + [0, 9]
    assert path_pts[0][2] == pytest.approx(50.0)
    assert path_pts[-1][2] == pytest.approx(59.0)
    zs = [v[2] for v in ribbon.vertices]
    assert min(zs) == pytest.approx(50.0)
    assert max(zs) == pytest.approx(59.0)


def test_build_switchback_input_guards():
    field = geo.WobbleField(0.0)
    radii = [100.0, 80.0]
    check_rings = terraces.build_check_rings((0, 0, 0), radii, 0.0, 3.0, 10.0, field)

    with pytest.raises(ValueError, match="at least 2"):
        ramp_mod.build_switchback_and_ribbon(
            (0, 0, 0), check_rings[:1], 0.08, 0.01, 4.0, 1.0, 0.5, 0.25, field
        )
    with pytest.raises(ValueError, match="max_ramp_grade"):
        ramp_mod.build_switchback_and_ribbon(
            (0, 0, 0), check_rings, 0.0, 0.01, 4.0, 1.0, 0.5, 0.25, field
        )
    with pytest.raises(ValueError, match="climb_steps"):
        ramp_mod.build_switchback_and_ribbon(
            (0, 0, 0), check_rings, 0.08, 0.01, 4.0, 1.0, 0.5, 0.25, field, climb_steps=0
        )


def test_fuller_hybrid_surrogate_end_to_end(fuller_preset):
    named_meshes, path_pts, report = run_surrogate.build_fuller_hybrid_surrogate(fuller_preset)

    assert report["ext_levels"] == 51
    assert report["int_levels"] == 12
    assert report["residential_blocks"] == 0
    assert report["max_observed_grade"] <= (
        fuller_preset["max_ramp_grade"] + fuller_preset["grade_tolerance"]
    )
    assert report["ramp_ribbon_faces"] > 2000
    assert report["total_faces"] > 10000
    assert len(path_pts) == report["ramp_path_points"]
    assert set(named_meshes) == {
        "ext_treads", "ext_risers", "int_treads", "int_risers",
        "central_floor", "residential_massing", "ramp_ribbon",
    }
    assert len(named_meshes["residential_massing"]) == 0


def test_fuller_hybrid_surrogate_with_residential_and_offset(fuller_preset):
    preset = dict(fuller_preset)
    preset["residential_depth"] = 5.0
    named_meshes, path_pts, report = run_surrogate.build_fuller_hybrid_surrogate(
        preset, center_pt=(100.0, -50.0, 25.0)
    )
    assert report["residential_blocks"] == 50
    assert len(named_meshes["residential_massing"]) > 0
    assert path_pts[0][2] == pytest.approx(25.0)
    assert path_pts[-1][2] == pytest.approx(25.0 + preset["crater_depth"])


def test_run_surrogate_main_writes_to_tmp_dir(tmp_path, monkeypatch, capsys):
    written_3dm = []
    monkeypatch.setattr(
        export, "write_3dm", lambda meshes, path: written_3dm.append((len(meshes), path))
    )

    report = run_surrogate.main([str(tmp_path)])
    captured = capsys.readouterr()

    assert "Fuller hybrid surrogate build: PASS" in captured.out
    assert (tmp_path / "fuller_hybrid_surrogate.obj").is_file()
    assert (tmp_path / "ramp_path.obj").is_file()
    assert len(written_3dm) == 1
    assert written_3dm[0][1] == str(tmp_path / "fuller_hybrid_surrogate.3dm")
    assert report["ext_levels"] == 51
