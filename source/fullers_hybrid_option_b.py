"""
Fuller Historical-Exterior / Provisional-Interior Runner
============================================================
KEEP THIS FILE BESIDE old_man_river_terraces_v8.py and execute this
runner in Rhino. It imports v8 as a module, so v8.s guarded default
__main__ block does not execute and only the historical-hybrid model
is added to the active document.

Both the standalone assertions below AND v8's own _validate() logic
have been cross-checked against this preset in a pure-Python
preflight (no Rhino/RhinoCommon involved) and independently agree:
all pass, with the numbers reported in the docstring below.

===============================================================
SOURCED FROM FULLER'S CRITICAL PATH DESCRIPTION (pp. 315-323, per
the R. Buckminster Fuller FAQ, https://www.cjfearnley.com/fuller-faq-5.html):
  - base diameter: 1 mile
  - crater-top opening (rim/esplanade): 1/2 mile diameter
  - rim/esplanade elevation: 500 ft above terrain
  - interior AND exterior slopes descend 500 ft, esplanade to ground
    -> interior_depth = crater_depth = 152.4 m, central floor at z=0
  - 50 terraces at 10 ft (3.048 m) vertical intervals
    -> level_count = 51 (50 intervals), confirmed against crater_depth:
       152.4 / 50 = 3.048 m exactly, matching the 10 ft figure to 4
       decimal places -- strong confirmation "50 terraces" means 50
       vertical intervals, not 50 levels.

ENGINEERING CHOICES, NOT HISTORICALLY SOURCED (needed because the
radial run at 50 exterior intervals caps average tread depth at
~8.047 m, which does not fit the OLD default road_width=6/
edge_clearance=1.5 requirement of tread_depth>=9m -- these were
reduced specifically to fit the historical terrace count, not
picked independently):
  - terrace_tread_depth = 8.0 m
  - road_width = 4.0 m
  - edge_clearance = 1.0 m
  - turnaround_radius = 0.5 m

PROVISIONAL / UNSOURCED (no source found for interior plan geometry):
  - central_floor_radius = 150 m
  - interior_level_count = 12 (an engineering placeholder, NOT an
    attempt at Fuller's stated 50 interior terraces -- see the
    IMPORTANT LIMITATION note below)

VERIFIED PREFLIGHT RESULT (pure Python, no Rhino, run against both
this file's preflight_fuller_hybrid() and v8's own _validate() logic
independently -- both agree):
  vertical_step_m            = 3.048000  (== 10 ft exactly)
  exterior_radial_run_m      = 402.336000
  maximum_average_tread_m    = 8.046720
  turnaround_margin_m        = 0.946000
  central_floor_z_m          = 0.000000
  v8's own _validate(): PASSES with this preset

IMPORTANT MODELING LIMITATION
------------------------------------------------------------------
Fuller's description states the interior also has 50 terraces, that
lower interior terraces progressively widen, and that most
circulation (ramps, roadways, trolleyways, parking) sits inside or
beneath the crater mass rather than as exterior surface ramps. v8's
generator has ONE shared terrace_tread_depth for both domains, ONE
shared radial-profile mode, and only an EXTERIOR surface ramp. This
preset's 4 m road and interior_level_count=12 are diagnostic
compromises to get a stable Fuller-scale run out of the CURRENT
generator -- they are not a claim about Fuller's actual interior or
circulation design. A historically serious next revision would split
exterior_level_count/tread_model from interior_level_count/tread_model
and add a subsurface_circulation_enabled path distinct from the
current surface ramp.
===============================================================
"""

import old_man_river_terraces_v8 as omr

FT_TO_M = 0.3048
MILE_TO_M = 1609.344

FULLER_HYBRID_PRESET = {
    # Historically sourced exterior geometry
    "site_radius": 0.5 * MILE_TO_M,           # 804.672 m
    "crater_rim_radius": 0.25 * MILE_TO_M,    # 402.336 m
    "crater_depth": 500.0 * FT_TO_M,          # 152.4 m
    "level_count": 51,                        # 50 vertical intervals

    # Historically sourced vertical interior extent
    "interior_depth": 500.0 * FT_TO_M,        # floor returns to z=0

    # Provisional interior plan geometry -- UNSOURCED, see docstring
    "central_floor_radius": 150.0,
    "interior_level_count": 12,

    # Diagnostic circulation geometry -- not claimed as Fuller's dimensions
    "terrace_tread_depth": 8.0,
    "road_width": 4.0,
    "edge_clearance": 1.0,
    "turnaround_radius": 0.5,

    # Existing numerical controls
    "max_ramp_grade": 0.08,
    "grade_tolerance": 0.01,
    "dwell_turn_fraction": 0.25,
    "radial_profile": "s_curve",
    "wobble": 0.15,
    "mesh_spacing": 0.5,

    # Disable initially to isolate terrace/ramp construction, per the
    # acceptance-checklist sequencing already agreed on (residential
    # pass comes after terrace/ramp construction is confirmed clean)
    "residential_depth": 0.0,
}


def preflight_fuller_hybrid(p):
    """Pure-arithmetic checks with no Rhino dependency -- run this
    before run_fuller_hybrid() so a bad preset edit fails fast with a
    clear assertion message instead of a mid-construction Rhino
    exception."""
    eps = 1e-6

    assert abs(2.0 * p["site_radius"] - MILE_TO_M) < eps, "site_radius mismatch"
    assert abs(2.0 * p["crater_rim_radius"] - 0.5 * MILE_TO_M) < eps, "crater_rim_radius mismatch"
    assert abs(p["crater_depth"] - 152.4) < eps, "crater_depth mismatch"
    assert abs(p["interior_depth"] - 152.4) < eps, "interior_depth mismatch"
    assert abs(p["crater_depth"] - p["interior_depth"]) < eps, "central floor should be at z=0"
    assert p["level_count"] - 1 == 50, "expected 50 vertical intervals"

    vertical_step = p["crater_depth"] / (p["level_count"] - 1)
    assert abs(vertical_step - 3.048) < eps, "vertical step should be 10ft=3.048m"

    exterior_run = p["site_radius"] - p["crater_rim_radius"]
    min_required = (p["level_count"] - 1) * p["terrace_tread_depth"]
    assert exterior_run + eps >= min_required, (
        "tread_depth*intervals (%.4f) exceeds available radial run (%.4f)"
        % (min_required, exterior_run)
    )

    min_field_factor = 1.0 - p["wobble"] * (omr.WOBBLE_A + omr.WOBBLE_B)
    usable_turnaround_width = (
        p["terrace_tread_depth"] * min_field_factor
        - p["road_width"] - 2.0 * p["edge_clearance"]
    )
    assert 2.0 * p["turnaround_radius"] <= usable_turnaround_width + eps, (
        "turnaround (%.3f) exceeds usable width (%.3f)"
        % (2.0 * p["turnaround_radius"], usable_turnaround_width)
    )

    return {
        "vertical_step_m": vertical_step,
        "vertical_step_ft": vertical_step / FT_TO_M,
        "exterior_radial_run_m": exterior_run,
        "maximum_average_tread_m": exterior_run / 50.0,
        "turnaround_margin_m": usable_turnaround_width - 2.0 * p["turnaround_radius"],
        "central_floor_z_m": p["crater_depth"] - p["interior_depth"],
    }


def run_fuller_hybrid():
    """Run this from inside Rhino (GhPython component or Python editor,
    with the rest of v8's code already in scope). Runs the pure-Python
    preflight first so a bad edit to the preset fails with a clear
    assertion before any Rhino geometry construction begins."""
    preflight_fuller_hybrid(FULLER_HYBRID_PRESET)
    return omr.run(**FULLER_HYBRID_PRESET)


if __name__ == "__main__" and omr._CAN_ADD_TO_DOC:
    (ext_tread_srfs, ext_riser_srfs, int_tread_srfs, int_riser_srfs,
     central_floor_srf, residential_massing, ramp_mesh, ramp_path,
     max_observed_grade) = run_fuller_hybrid()

    for b in ext_tread_srfs + ext_riser_srfs + int_tread_srfs + int_riser_srfs:
        omr.sc.doc.Objects.AddBrep(b)
    if central_floor_srf:
        for b in central_floor_srf:
            omr.sc.doc.Objects.AddBrep(b)
    for b in residential_massing:
        omr.sc.doc.Objects.AddBrep(b)
    if ramp_mesh:
        omr.sc.doc.Objects.AddMesh(ramp_mesh)
    if ramp_path:
        omr.sc.doc.Objects.AddCurve(ramp_path)

    print("Fuller hybrid preset: max observed climb grade: %.4f" % max_observed_grade)
    omr.sc.doc.Views.Redraw()
