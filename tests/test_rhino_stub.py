"""Offline tests for rhino_stub, preset loader, and run_preflight."""

import sys

import pytest

import run_preflight
from surrogate import preset as preset_mod


def test_rhino_stub_import_and_attribute_error():
    preset_mod.ensure_extracted_paths()
    import Rhino
    import Rhino.Geometry as rg

    assert Rhino is not None
    assert not hasattr(rg, "Point3d")
    with pytest.raises(AttributeError, match="rhino_stub"):
        _ = rg.Point3d
    with pytest.raises(AttributeError, match="Curve"):
        _ = rg.Curve


def test_ensure_extracted_paths_is_idempotent():
    preset_mod.ensure_extracted_paths()
    first_count = sys.path.count(preset_mod.RHINO_STUB_DIR)
    preset_mod.ensure_extracted_paths()
    assert sys.path.count(preset_mod.RHINO_STUB_DIR) == first_count == 1
    assert sys.path.count(preset_mod.EXTRACTED_DIR) == 1


def test_preflight_matches_documented_values():
    result = run_preflight.run_preflight()
    assert result["vertical_step_m"] == pytest.approx(3.048, abs=1e-6)
    assert result["vertical_step_ft"] == pytest.approx(10.0, abs=1e-6)
    assert result["exterior_radial_run_m"] == pytest.approx(402.336, abs=1e-6)
    assert result["maximum_average_tread_m"] == pytest.approx(8.04672, abs=1e-6)
    assert result["turnaround_margin_m"] == pytest.approx(0.946, abs=1e-6)
    assert result["central_floor_z_m"] == pytest.approx(0.0, abs=1e-6)


def test_preflight_rejects_bad_preset(fuller_preset):
    bad = dict(fuller_preset)
    bad["crater_depth"] = 100.0
    with pytest.raises(AssertionError, match="crater_depth"):
        run_preflight.run_preflight(bad)


def test_run_preflight_main_prints_pass(capsys):
    res = run_preflight.main()
    captured = capsys.readouterr()
    assert "Fuller hybrid preflight: PASS" in captured.out
    assert "vertical_step_m" in captured.out
    assert res["vertical_step_m"] == pytest.approx(3.048, abs=1e-6)
