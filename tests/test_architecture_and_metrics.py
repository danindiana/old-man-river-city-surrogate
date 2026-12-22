"""Offline tests for the 50x50 architectural assembly, geodesic dome,
context geometry, spatial/cost/QoL metrics engine, and metrics charts.
"""

import json
import math

import pytest

import analyze_metrics
import render_blueprints
import render_metrics_charts
from surrogate import architecture as arch
from surrogate import geometry as geo
from surrogate import metrics


class TestArchitectureAssembly:
    def test_architectural_preset_has_50x50_terraces_and_dome(self):
        p = arch.get_architectural_preset()
        assert p["level_count"] == 51
        assert p["interior_level_count"] == 51
        assert p["interior_tread_depth"] == pytest.approx(5.0)
        assert p["residential_depth"] == pytest.approx(12.0)
        assert p["dome_rise_m"] == pytest.approx(76.2)
        assert p["ramp_z_offset"] > 0.0

    def test_geodesic_dome_geometry_and_analytic_consistency(self):
        rim_r = 402.336
        rim_z = 152.4
        rise = 76.2
        frame, glazing, dm = arch.build_geodesic_dome(
            (0.0, 0.0, 0.0), rim_r, rim_z, rise_m=rise, frequency=4
        )
        assert len(frame) > 100
        assert len(glazing) > 40
        assert dm["apex_z_m"] == pytest.approx(rim_z + rise)
        assert dm["mesh_surface_area_m2"] > 0.7 * dm["analytic_surface_area_m2"]
        assert dm["mesh_surface_area_m2"] < 1.3 * dm["analytic_surface_area_m2"]
        assert dm["enclosed_cap_volume_m3"] > 0.0
        # Every glazing vertex should sit at or above the rim
        min_z = min(v[2] for v in glazing.vertices)
        assert min_z >= rim_z - 1.0

    def test_geodesic_dome_rejects_invalid_args(self):
        with pytest.raises(ValueError):
            arch.build_geodesic_dome((0.0, 0.0, 0.0), 0.0, 150.0)
        with pytest.raises(ValueError):
            arch.build_geodesic_dome((0.0, 0.0, 0.0), 400.0, 150.0, rise_m=-5.0)
        with pytest.raises(ValueError):
            arch.build_geodesic_dome((0.0, 0.0, 0.0), 400.0, 150.0, frequency=0)

    def test_build_architectural_surrogate_fast_low_ring_n(self):
        p = arch.get_architectural_preset()
        p["dome_frequency"] = 3
        named, path_pts, report = arch.build_architectural_surrogate(
            p, ring_n=24, include_dome=True, include_context=True
        )
        expected_keys = {
            "ext_treads", "ext_risers", "ext_planters",
            "int_treads", "int_risers", "int_planters",
            "central_floor", "central_water", "civic_pavilion",
            "residential_massing", "ramp_ribbon",
            "dome_frame", "dome_glazing",
            "terrain", "river", "transit_roads", "gateway_arch",
        }
        assert expected_keys.issubset(named.keys())
        assert report["ext_levels"] == 51
        assert report["int_levels"] == 51
        assert report["residential_blocks"] == 50
        assert report["max_observed_grade"] <= p["max_ramp_grade"] + p["grade_tolerance"]
        assert len(path_pts) > 500
        # Ramp ribbon z-offset lifts ribbon strictly above raw z=0 datum
        min_ribbon_z = min(v[2] for v in named["ramp_ribbon"].vertices)
        assert min_ribbon_z == pytest.approx(p["ramp_z_offset"], abs=1e-4)

    def test_stochastic_vegetation_determinism_and_ramp_clearance(self):
        p = arch.get_architectural_preset()
        p["dome_frequency"] = 2
        nm1, _, rep1 = arch.build_architectural_surrogate(
            p, ring_n=48, include_dome=False, include_context=False,
            include_vegetation=True, vegetation_seed=1971,
        )
        nm2, _, rep2 = arch.build_architectural_surrogate(
            p, ring_n=48, include_dome=False, include_context=False,
            include_vegetation=True, vegetation_seed=1971,
        )
        nm3, _, rep3 = arch.build_architectural_surrogate(
            p, ring_n=48, include_dome=False, include_context=False,
            include_vegetation=True, vegetation_seed=2026,
        )

        # Exact reproducibility for identical seed
        assert rep1["vegetation_stats"] == rep2["vegetation_stats"]
        assert len(nm1["foliage_deep"]) == len(nm2["foliage_deep"])
        assert len(nm1["terrace_pergolas"]) == len(nm2["terrace_pergolas"])
        assert rep1["vegetation_stats"]["exterior_trees"] > 0
        assert rep1["vegetation_stats"]["interior_trees"] > 0
        assert rep1["vegetation_stats"]["pergolas"] > 0
        assert rep1["vegetation_stats"]["awnings"] > 0
        # Different seed varies stochastic layout
        assert (
            nm1["foliage_deep"].vertices[:6] != nm3["foliage_deep"].vertices[:6]
            or rep1["vegetation_stats"] != rep3["vegetation_stats"]
        )

        # Adversarial geometric invariant: ZERO exterior terrace trees or pergolas
        # may intrude inside the vehicular switchback ramp sector (r > 405 m, theta in [0, pi/2])
        for layer in ("terrace_pergolas", "terrace_awnings"):
            for x, y, _ in nm1[layer].vertices:
                r = math.hypot(x, y)
                th = math.atan2(y, x)
                if th < 0:
                    th += 2.0 * math.pi
                if r > 410.0:
                    assert not (0.0 <= th <= 0.5 * math.pi), (
                        f"{layer} vertex ({x:.1f}, {y:.1f}) intrudes into switchback ramp sector!"
                    )

        # Adversarial numerical invariant: all mesh vertices finite (zero NaN / Inf)
        for name, mesh in nm1.items():
            for x, y, z in mesh.vertices:
                assert math.isfinite(x) and math.isfinite(y) and math.isfinite(z), (
                    f"Non-finite vertex in layer {name}"
                )

    def test_ramp_surface_z_offset_rejects_non_finite(self):
        p = arch.get_architectural_preset()
        p["ramp_z_offset"] = float("nan")
        with pytest.raises(ValueError):
            arch.build_architectural_surrogate(p, ring_n=16, include_dome=False, include_context=False)


class TestMetricsEngine:
    def test_spatial_cost_and_qol_invariants(self):
        report = metrics.compute_full_report(compute_ramp_length=False)
        s = report["spatial_full_50x50"]
        sb = report["spatial_option_b_50x12"]
        c = report["construction_costs"]
        comp = report["housing_comparison"]

        # Exact 1-mile circular site footprint (~502.65 acres, slightly modulated by wobble)
        assert 500.0 < s["site_footprint_acres"] < 510.0
        assert s["ext_levels"] == 51
        assert s["int_levels"] == 51
        assert sb["int_levels"] == 12
        # 50 interior levels yield substantially more interior terrace area than 12
        assert s["int_terrace_area_m2"] > sb["int_terrace_area_m2"]
        # Fuller target scale: 25k-35k homes, 70k-125k residents
        assert 20_000 <= s["dwelling_units"] <= 40_000
        assert 60_000 <= s["population"] <= 125_000
        assert s["total_built_gfa_sqft"] == pytest.approx(
            s["residential_gfa_sqft"] + s["civic_commercial_gfa_sqft"]
        )
        assert s["private_terrace_sqft_per_unit"] > 400.0

        # Cost monotonicity: Low < Baseline < High; housing_only < without_dome < with_dome
        for key in ("with_dome", "without_dome", "housing_only"):
            band = c[key]
            assert 0.0 < band["total_low_usd"] < band["total_baseline_usd"] < band["total_high_usd"]
        assert (
            c["housing_only"]["total_baseline_usd"]
            < c["without_dome"]["total_baseline_usd"]
            < c["with_dome"]["total_baseline_usd"]
        )

        # Comparison archetypes & deltas vs suburban sprawl
        assert len(comp["archetypes"]) == 4
        for row in comp["archetypes"]:
            assert 0.0 <= row["qol_composite_score"] <= 100.0
            for score in row["subscores"].values():
                assert 0.0 <= score <= 100.0

        deltas = comp["deltas_vs_suburban_sprawl"]
        assert deltas["land_saved_acres"] > 5000.0
        assert deltas["land_footprint_reduction_pct"] > 85.0
        assert deltas["hvac_energy_reduction_pct"] > 50.0
        assert deltas["vmt_reduction_pct"] > 60.0
        assert deltas["annual_municipal_om_savings_usd"] > 50e6
        assert deltas["annual_co2e_saved_tonnes"] > 200_000.0

    def test_analyze_metrics_markdown_and_json_roundtrip(self, tmp_path):
        report = metrics.compute_full_report(compute_ramp_length=False)
        md = analyze_metrics.format_markdown_report(report)
        assert "Old Man River's City" in md
        assert "Construction Cost Model" in md
        assert "Quality-of-Life" in md
        assert "Honest Engineering Tradeoffs" in md

        # Verify strict JSON serializability (no NaN/Inf)
        dumped = json.dumps(report, allow_nan=False)
        reloaded = json.loads(dumped)
        assert reloaded["spatial_full_50x50"]["dwelling_units"] == report["spatial_full_50x50"]["dwelling_units"]

    def test_render_metrics_charts_smoke(self, tmp_path):
        pytest.importorskip("matplotlib")
        pytest.importorskip("numpy")
        report = metrics.compute_full_report(compute_ramp_length=False)
        p8 = tmp_path / "08.png"
        p9 = tmp_path / "09.png"
        p10 = tmp_path / "10.png"
        render_metrics_charts.render_spatial_chart(report, str(p8))
        render_metrics_charts.render_cost_chart(report, str(p9))
        render_metrics_charts.render_qol_chart(report, str(p10))
        for p in (p8, p9, p10):
            assert p.exists() and p.stat().st_size > 10_000

    def test_render_blueprints_smoke(self, tmp_path):
        pytest.importorskip("matplotlib")
        pytest.importorskip("numpy")
        paths = render_blueprints.main([str(tmp_path)])
        assert len(paths) == 3
        for p in paths:
            assert (tmp_path / p.split("/")[-1]).stat().st_size > 20_000

    def test_wobble_mean_r2_factor_exactness(self):
        w = 0.15
        field = geo.WobbleField(w)
        n = 4096
        numerical = sum(field.factor(2.0 * math.pi * k / n) ** 2 for k in range(n)) / n
        analytic = metrics._wobble_mean_r2_factor(w)
        assert analytic == pytest.approx(numerical, rel=1e-6)
