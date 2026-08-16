#!/usr/bin/env python3
"""2D radial-section (r vs z) diagram of the Fuller hybrid surrogate.

The 3D model here is a shell/loft surface, exactly like v8's own Brep
lofts (zero thickness, no solid interior -- see v8's NOTES item 4:
"not boolean-cut into the tread/riser mass"). A 3D boolean cutaway
therefore has nothing solid to reveal; a Blender attempt at one on
this model produced no visible cut (confirmed, not used). The
meaningful "section" for a shell model is this: the nominal r(z)
step profile of both terrace domains plus the ramp's actual r(z)
trace overlaid, which directly shows whether the ramp tracks the
terrace steps -- exactly the question a section is for.
"""
import os
import sys
import math

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO_ROOT, "rhino_stub"))
sys.path.insert(0, os.path.join(REPO_ROOT, "source"))
sys.path.insert(0, REPO_ROOT)
sys.path.insert(0, HERE)  # run_surrogate.py lives alongside this script

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import fullers_hybrid_option_b as fh
from surrogate import geometry as geo
from run_surrogate import build_fuller_hybrid_surrogate


def staircase(level_radii, z_low, z_high, tread_depth, shrinking):
    """Outer-edge (r, z) polyline for a terrace domain's step profile,
    nominal (wobble-averaged, field=1) cross-section."""
    level_count = len(level_radii)
    rs, zs = [], []
    for i in range(level_count):
        t = float(i) / float(level_count - 1)
        z = z_low + t * (z_high - z_low)
        outer_r = level_radii[i]
        inner_r = max(outer_r - tread_depth, 0.0) if shrinking else outer_r + tread_depth
        rs += [outer_r, inner_r]
        zs += [z, z]
        if i < level_count - 1:
            next_z = z_low + (float(i + 1) / float(level_count - 1)) * (z_high - z_low)
            next_outer = level_radii[i + 1]
            rs += [next_outer]
            zs += [next_z]
    return rs, zs


def main():
    preset = fh.FULLER_HYBRID_PRESET
    named_meshes, path_pts, report = build_fuller_hybrid_surrogate(preset)

    ext_radii = geo.compute_level_radii(
        preset["site_radius"], preset["crater_rim_radius"],
        preset["level_count"], preset["terrace_tread_depth"],
        preset["radial_profile"],
    )
    central_floor_z = preset["crater_depth"] - preset["interior_depth"]
    int_radii = geo.compute_level_radii(
        preset["crater_rim_radius"], preset["central_floor_radius"],
        preset["interior_level_count"], preset["terrace_tread_depth"],
        preset["radial_profile"],
    )

    ext_r, ext_z = staircase(ext_radii, 0.0, preset["crater_depth"],
                              preset["terrace_tread_depth"], shrinking=True)
    int_r, int_z = staircase(int_radii, preset["crater_depth"], central_floor_z,
                              preset["terrace_tread_depth"], shrinking=True)

    ramp_r = [math.hypot(x, y) for x, y, z in path_pts]
    ramp_z = [z for x, y, z in path_pts]

    fig, ax = plt.subplots(figsize=(12, 7), dpi=150)
    ax.plot(ext_r, ext_z, color="#8a7d5c", lw=1.6, label="exterior terrace profile (nominal)")
    ax.plot(int_r, int_z, color="#4f7a68", lw=1.6, label="interior terrace profile (nominal)")
    ax.plot([0, preset["central_floor_radius"]], [central_floor_z, central_floor_z],
            color="#2f6e4e", lw=2.5, label="central floor")
    ax.plot(ramp_r, ramp_z, color="#d9251c", lw=1.0, alpha=0.85, label="switchback ramp path")

    ax.axhline(0.0, color="#999999", lw=0.6, ls=":")
    ax.axhline(preset["crater_depth"], color="#999999", lw=0.6, ls=":")
    ax.text(preset["site_radius"] * 1.01, 0.0, " site datum z=0", va="center", fontsize=8, color="#666666")
    ax.text(preset["site_radius"] * 1.01, preset["crater_depth"],
            " rim/esplanade z=%.1fm" % preset["crater_depth"], va="center", fontsize=8, color="#666666")

    ax.set_xlabel("radius from center (m)")
    ax.set_ylabel("elevation z (m)")
    ax.set_title(
        "Old Man River City -- Fuller hybrid, nominal radial section\n"
        "(wobble-averaged terrace profile; ramp path is the actual "
        "3D-verified trace, angle varies)"
    )
    ax.set_xlim(0, preset["site_radius"] * 1.05)
    ax.set_ylim(-5, preset["crater_depth"] * 1.08)
    ax.set_aspect("equal", adjustable="box")
    ax.legend(loc="upper right", fontsize=9, framealpha=0.9)
    ax.grid(True, alpha=0.25, lw=0.5)

    out_path = os.path.join(REPO_ROOT, "output", "renders", "07_radial_section.png")
    fig.tight_layout()
    fig.savefig(out_path)
    print("wrote:", out_path)


if __name__ == "__main__":
    main()
