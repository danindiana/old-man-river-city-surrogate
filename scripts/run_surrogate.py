#!/usr/bin/env python3
"""Linux-native mesh surrogate for run_fuller_hybrid() (the Fuller
historical-exterior/provisional-interior preset from
fullers_hybrid_option_b.py). Builds real, exportable geometry --
terrace tread/riser meshes, central floor, residential massing shell,
and the verified switchback ramp ribbon -- using the surrogate/
package instead of RhinoCommon, since rhino3dm (installed this
session) does not expose the NURBS loft/offset/intersection ops v8
depends on. See SESSION.md for what this does and does not prove.

Usage: python3 scripts/run_surrogate.py [output_dir]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO_ROOT, "rhino_stub"))
sys.path.insert(0, os.path.join(REPO_ROOT, "source"))
sys.path.insert(0, REPO_ROOT)

import fullers_hybrid_option_b as fh  # noqa: E402 -- needs rhino_stub on path first

from surrogate import geometry as geo
from surrogate import terraces
from surrogate import ramp as ramp_mod
from surrogate import residential
from surrogate import export
from surrogate.mesh import Mesh


def build_fuller_hybrid_surrogate(preset, center_pt=(0.0, 0.0, 0.0)):
    preflight = fh.preflight_fuller_hybrid(preset)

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

    field = geo.WobbleField(preset["wobble"])

    ext_radii = geo.compute_level_radii(
        preset["site_radius"], preset["crater_rim_radius"],
        preset["level_count"], preset["terrace_tread_depth"],
        preset["radial_profile"],
    )
    ext_tread_meshes, ext_riser_meshes, ext_rings = terraces.build_terrace_domain(
        center_pt, ext_radii, 0.0, preset["crater_depth"],
        preset["terrace_tread_depth"], field,
        skip_first_tread=False, skip_last_tread=False,
    )

    central_floor_z = preset["crater_depth"] - preset["interior_depth"]
    int_radii = geo.compute_level_radii(
        preset["crater_rim_radius"], preset["central_floor_radius"],
        preset["interior_level_count"], preset["terrace_tread_depth"],
        preset["radial_profile"],
    )
    int_tread_meshes, int_riser_meshes, int_rings = terraces.build_terrace_domain(
        center_pt, int_radii, preset["crater_depth"], central_floor_z,
        preset["terrace_tread_depth"], field,
        skip_first_tread=True, skip_last_tread=True,
    )

    central_floor_mesh = terraces.build_central_floor(
        center_pt, preset["central_floor_radius"], central_floor_z, field
    )

    riser_point_pairs = [
        (ext_rings[i][3], ext_rings[i + 1][0]) for i in range(len(ext_rings) - 1)
    ]
    residential_blocks = residential.build_residential_massing(
        riser_point_pairs, preset["residential_depth"], center_pt
    )

    # Fine-resolution rings just for containment ray-casts (see
    # terraces.build_check_rings) -- ext_rings itself stays at the
    # coarse mesh resolution used for the visible geometry above.
    check_rings = terraces.build_check_rings(
        center_pt, ext_radii, 0.0, preset["crater_depth"],
        preset["terrace_tread_depth"], field,
    )

    path_pts, max_observed_grade, ribbon_mesh = ramp_mod.build_switchback_and_ribbon(
        center_pt, check_rings, preset["max_ramp_grade"], preset["grade_tolerance"],
        preset["road_width"], preset["edge_clearance"], preset["turnaround_radius"],
        preset["dwell_turn_fraction"], field,
    )

    named_meshes = {
        "ext_treads": terraces.combine(ext_tread_meshes),
        "ext_risers": terraces.combine(ext_riser_meshes),
        "int_treads": terraces.combine(int_tread_meshes),
        "int_risers": terraces.combine(int_riser_meshes),
        "central_floor": central_floor_mesh or Mesh(),
        "residential_massing": terraces.combine(residential_blocks),
        "ramp_ribbon": ribbon_mesh,
    }

    report = {
        "preflight": preflight,
        "max_observed_grade": max_observed_grade,
        "ext_levels": len(ext_rings),
        "int_levels": len(int_rings),
        "ramp_path_points": len(path_pts),
        "ramp_ribbon_faces": len(ribbon_mesh),
        "residential_blocks": len(residential_blocks),
        "total_faces": sum(len(m) for m in named_meshes.values()),
    }
    return named_meshes, path_pts, report


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO_ROOT, "output")
    os.makedirs(out_dir, exist_ok=True)

    named_meshes, path_pts, report = build_fuller_hybrid_surrogate(fh.FULLER_HYBRID_PRESET)

    obj_path = os.path.join(out_dir, "fuller_hybrid_surrogate.obj")
    dm_path = os.path.join(out_dir, "fuller_hybrid_surrogate.3dm")
    export.write_obj(named_meshes, obj_path)
    export.write_3dm(named_meshes, dm_path)

    path_obj = os.path.join(out_dir, "ramp_path.obj")
    with open(path_obj, "w") as f:
        f.write("o ramp_path\n")
        for x, y, z in path_pts:
            f.write("v %.6f %.6f %.6f\n" % (x, y, z))
        f.write("l " + " ".join(str(i + 1) for i in range(len(path_pts))) + "\n")

    print("Fuller hybrid surrogate build: PASS")
    print("  preflight:")
    for k, v in report["preflight"].items():
        print(f"    {k:28s} = {v:.6f}")
    print(f"  max_observed_grade        = {report['max_observed_grade']:.4f} "
          f"(limit {fh.FULLER_HYBRID_PRESET['max_ramp_grade']:.4f} "
          f"+tol {fh.FULLER_HYBRID_PRESET['grade_tolerance']:.4f})")
    print(f"  exterior levels           = {report['ext_levels']}")
    print(f"  interior levels           = {report['int_levels']}")
    print(f"  ramp path points          = {report['ramp_path_points']}")
    print(f"  ramp ribbon faces         = {report['ramp_ribbon_faces']}")
    print(f"  residential blocks        = {report['residential_blocks']}")
    print(f"  total mesh faces          = {report['total_faces']}")
    print(f"  wrote: {obj_path}")
    print(f"  wrote: {dm_path}")
    print(f"  wrote: {path_obj}")


if __name__ == "__main__":
    main()
