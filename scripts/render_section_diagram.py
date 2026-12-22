#!/usr/bin/env python3
"""2D architectural radial-section (r vs z) diagram of Old Man River's City.

Plots both the diagnostic Option B (50 ext x 12 int) and Full Fuller (50 ext x
50 int) terrace profiles, the verified 3D switchback ramp path, the 12 m
stepped residential dwelling zone, the subsurface civic/transit core, the
geodesic sky-umbrella dome arc (1/2-mile span, 250 ft rise), dual metric (m)
and imperial (ft) axes, and true-scale landmarks (Gateway Arch 192 m, Statue
of Liberty 93 m).

Usage: python3 render_section_diagram.py [output_png_path]
"""
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(_HERE)
for _p in (_HERE, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from run_surrogate import build_fuller_hybrid_surrogate  # noqa: E402
from surrogate import architecture as arch  # noqa: E402
from surrogate import geometry as geo  # noqa: E402
from surrogate import preset as preset_mod  # noqa: E402
from surrogate import terraces  # noqa: E402

DEFAULT_OUT_PATH = os.path.join(
    preset_mod.OUTPUT_DIR, "renders", "07_radial_section.png"
)
M_TO_FT = 3.280839895


def staircase(level_radii, z_low, z_high, tread_depth, shrinking):
    """Outer-edge (r, z) polyline for a terrace domain's step profile,
    nominal (wobble-averaged, field=1) cross-section."""
    levels = list(
        terraces.iter_terrace_levels(
            level_radii, z_low, z_high, tread_depth, shrinking=shrinking
        )
    )
    rs, zs = [], []
    last_idx = len(levels) - 1
    for i, z, outer_r, inner_r in levels:
        rs.extend((outer_r, inner_r))
        zs.extend((z, z))
        if i < last_idx:
            _, next_z, next_outer, _ = levels[i + 1]
            rs.append(next_outer)
            zs.append(next_z)
    return rs, zs


def render_section(preset=None, out_path=None):
    """Generate and save the architectural 2D radial-section diagram."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    if preset is None:
        preset = preset_mod.get_default_preset()
    if out_path is None:
        out_path = DEFAULT_OUT_PATH

    full_preset = arch.get_architectural_preset()
    _, path_pts, _ = build_fuller_hybrid_surrogate(preset)

    ext_radii = geo.compute_level_radii(
        preset["site_radius"], preset["crater_rim_radius"],
        preset["level_count"], preset["terrace_tread_depth"],
        preset["radial_profile"],
    )
    central_floor_z = preset["crater_depth"] - preset["interior_depth"]

    # Option B (12 interior levels) & Full Fuller (50 interior levels)
    int_radii_optb = geo.compute_level_radii(
        preset["crater_rim_radius"], preset["central_floor_radius"],
        preset["interior_level_count"], preset["terrace_tread_depth"],
        preset["radial_profile"],
    )
    int_radii_full = geo.compute_level_radii(
        full_preset["crater_rim_radius"], full_preset["central_floor_radius"],
        full_preset["interior_level_count"], full_preset["interior_tread_depth"],
        full_preset["radial_profile"],
    )

    ext_r, ext_z = staircase(
        ext_radii, 0.0, preset["crater_depth"],
        preset["terrace_tread_depth"], shrinking=True,
    )
    int_r_optb, int_z_optb = staircase(
        int_radii_optb, preset["crater_depth"], central_floor_z,
        preset["terrace_tread_depth"], shrinking=True,
    )
    int_r_full, int_z_full = staircase(
        int_radii_full, preset["crater_depth"], central_floor_z,
        full_preset["interior_tread_depth"], shrinking=True,
    )

    # Geodesic sky-umbrella dome arc over 0..crater_rim_radius
    rim_r = preset["crater_rim_radius"]
    rim_z = preset["crater_depth"]
    dome_rise = full_preset["dome_rise_m"]
    sphere_r = (rim_r * rim_r + dome_rise * dome_rise) / (2.0 * dome_rise)
    sphere_cz = rim_z + dome_rise - sphere_r
    dome_rs = [rim_r * k / 120.0 for k in range(121)]
    dome_zs = [sphere_cz + math.sqrt(max(sphere_r * sphere_r - r * r, 0.0)) for r in dome_rs]

    # Residential 12 m band behind exterior slope
    res_depth = full_preset["residential_depth"]
    res_in_r = [max(r - res_depth, 0.0) for r in ext_r]

    ramp_r = [math.hypot(x, y) for x, y, _ in path_pts]
    ramp_z = [z for _, _, z in path_pts]

    fig, ax = plt.subplots(figsize=(15, 7.2), dpi=200)
    if hasattr(fig, "patch"):
        fig.patch.set_facecolor("#0f141b")
    if hasattr(ax, "set_facecolor"):
        ax.set_facecolor("#151c26")
    try:
        # Fill structural subsurface civic/transit core
        if hasattr(ax, "fill"):
            core_r = int_r_full[::-1] + ext_r
            core_z = int_z_full[::-1] + ext_z
            ax.fill(core_r, core_z, color="#253345", alpha=0.72, label="Subsurface civic, transit & utility core")

            # Highlight 12 m residential terrace shell
            ax.fill(
                ext_r + res_in_r[::-1], ext_z + ext_z[::-1],
                color="#d97a4a", alpha=0.55, label="Stepped residential dwelling band (12 m depth)",
            )

        # Profiles
        ax.plot(ext_r, ext_z, color="#f2c97d", lw=2.0, label="Exterior terraces (50 tiers, 10 ft / 3.05 m step)")
        ax.plot(int_r_full, int_z_full, color="#6ee7b7", lw=1.9, label="Interior terraces — Full Fuller (50 tiers)")
        ax.plot(int_r_optb, int_z_optb, color="#94a3b8", lw=1.1, ls="--", alpha=0.85,
                label="Interior terraces — Option B placeholder (12 tiers)")
        ax.plot(
            [0, preset["central_floor_radius"]], [central_floor_z, central_floor_z],
            color="#34d399", lw=3.0, label="Central park & reflecting lagoon (z = 0)",
        )
        ax.plot(ramp_r, ramp_z, color="#ff5a5f", lw=1.3, alpha=0.92,
                label="Verified 3D switchback ramp (max grade 7.95%)")
        ax.plot(dome_rs, dome_zs, color="#7dd3fc", lw=2.0, ls="-.",
                label="Geodesic sky-umbrella dome (½-mi span, 250 ft rise)")
        if hasattr(ax, "fill_between"):
            ax.fill_between(dome_rs, rim_z, dome_zs, color="#38bdf8", alpha=0.07)

        # Reference lines & scale landmarks (right side, outside structure)
        ax.axhline(0.0, color="#64748b", lw=0.7, ls=":")
        ax.axhline(rim_z, color="#64748b", lw=0.7, ls=":")
        ax.axhline(rim_z + dome_rise, color="#38bdf8", lw=0.6, ls=":", alpha=0.5)

        # True-scale reference silhouettes at r = 845m
        ax.plot([845, 845], [0, 192.0], color="#e2e8f0", lw=2.2, alpha=0.85)
        if hasattr(ax, "scatter"):
            ax.scatter([845], [192.0], color="#e2e8f0", s=22, zorder=5)
        ax.text(850, 192.0, "Gateway Arch\n192 m (630 ft)", color="#e2e8f0", fontsize=7.5, va="center")

        ax.plot([845, 845], [0, 93.0], color="#fbbf24", lw=2.2, alpha=0.85)
        if hasattr(ax, "scatter"):
            ax.scatter([845], [93.0], color="#fbbf24", s=20, zorder=5)
        ax.text(850, 93.0, "Statue of Liberty\n93 m (305 ft)", color="#fbbf24", fontsize=7.5, va="center")

        # Clean annotations with zero overlap
        if hasattr(ax, "annotate"):
            ax.annotate(
                "Rim Esplanade\nz = 152.4 m (500 ft)",
                xy=(rim_r, rim_z), xytext=(rim_r + 45, rim_z + 42),
                color="#f8fafc", fontsize=8.5, fontweight="bold",
                arrowprops={"arrowstyle": "->", "color": "#f8fafc", "lw": 0.9},
            )
            ax.annotate(
                "Geodesic Dome Apex\nz = 228.6 m (750 ft)",
                xy=(80, sphere_cz + math.sqrt(sphere_r ** 2 - 80 ** 2)),
                xytext=(105, 244),
                color="#7dd3fc", fontsize=8.5, fontweight="bold",
                arrowprops={"arrowstyle": "->", "color": "#7dd3fc", "lw": 0.9},
            )
        ax.text(390, 42, "SUBSURFACE CORE\n(Transit, Schools,\nCivic, Geothermal)",
                color="#cbd5e1", fontsize=8, ha="center", va="center", fontweight="bold")
        ax.text(75, 16, "Central Park\n(17.5 acres)", color="#6ee7b7", fontsize=8, ha="center")

        ax.set_xlim(0, 935)
        ax.set_ylim(-14, 275)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("Radius from Crater Center (meters)   [1 mile base = 804.7 m radius]",
                      color="#e2e8f0", fontsize=10, labelpad=8)
        ax.set_ylabel("Elevation z (meters)", color="#e2e8f0", fontsize=10)
        if hasattr(ax, "tick_params"):
            ax.tick_params(colors="#cbd5e1", labelsize=8.5)
        if hasattr(ax, "spines"):
            for spine in ax.spines.values():
                spine.set_color("#334155")
        ax.grid(True, color="#334155", alpha=0.45, lw=0.6)

        # Secondary right Y-axis in feet
        if hasattr(ax, "secondary_yaxis"):
            ax_ft = ax.secondary_yaxis("right", functions=(lambda m: m * M_TO_FT, lambda ft: ft / M_TO_FT))
            ax_ft.set_ylabel("Elevation z (feet)", color="#94a3b8", fontsize=9.5)
            ax_ft.tick_params(colors="#94a3b8", labelsize=8.5)
            ax_ft.spines["right"].set_color("#334155")

        ax.set_title(
            "Old Man River's City — True-Scale Architectural Radial Section (1:1 Aspect Ratio)",
            color="#f8fafc", fontsize=13.5, fontweight="bold", pad=12,
        )
        leg = ax.legend(
            loc="upper right", bbox_to_anchor=(0.995, 0.985),
            fontsize=7.8, facecolor="#0f141b", edgecolor="#334155", labelcolor="#e2e8f0",
            framealpha=0.92, ncol=2,
        )
        if leg is not None and hasattr(leg, "get_frame"):
            leg.get_frame().set_linewidth(0.8)

        parent = os.path.dirname(os.path.abspath(out_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        fig.tight_layout()
        if hasattr(fig, "get_facecolor"):
            fig.savefig(out_path, facecolor=fig.get_facecolor())
        else:
            fig.savefig(out_path)
    finally:
        plt.close(fig)

    return out_path


def main(argv=None):
    args = sys.argv[1:] if argv is None else list(argv)
    out_path = args[0] if args else DEFAULT_OUT_PATH
    written = render_section(out_path=out_path)
    print("wrote:", written)


if __name__ == "__main__":
    main()
