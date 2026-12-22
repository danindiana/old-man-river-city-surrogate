#!/usr/bin/env python3
"""Generate CAD-style architectural floorplan and structural blueprints for
R. Buckminster Fuller's Old Man River's City.

Produces three publication-grade drafting plates (cyanotype blueprint style
with crisp architectural lineweights, dimension chains, door swings, room
schedules, north arrows, dual metric/imperial bars, and formal title blocks):
  1. 11_blueprint_master_plan.png       -- 1-Mile Site Master Plan & Zoning
  2. 12_blueprint_dwelling_floorplans.png -- 1:100 3-BR & 2-BR Terrace Floorplans + Section
  3. 13_blueprint_structural_sector.png -- 15-deg Pie-Slice Structural & Phasing Plan

Usage:
  python3 scripts/render_blueprints.py [out_dir]
"""

import math
import os
import sys

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from surrogate import architecture as arch  # noqa: E402
from surrogate import geometry as geo  # noqa: E402
from surrogate import preset as preset_mod  # noqa: E402

# Authentic architectural cyanotype blueprint palette
BP_BG = "#0a192f"
BP_PANEL = "#0e2240"
BP_GRID_MINOR = "#153055"
BP_GRID_MAJOR = "#1f4578"
BP_LINE = "#e6f4ff"
BP_CYAN = "#56ccf2"
BP_ACCENT = "#ffd166"
BP_GREEN = "#4ade80"
BP_CORAL = "#ff7b72"
BP_MUTED = "#89b4dc"
BP_WALL = "#c8e6ff"


def _draw_title_block(fig, sheet_no, title, subtitle, scale_text):
    """Draw a formal architectural blueprint border & bottom-right title block."""
    ax_b = fig.add_axes([0.0, 0.0, 1.0, 1.0], facecolor="none")
    ax_b.set_xlim(0, 1)
    ax_b.set_ylim(0, 1)
    ax_b.axis("off")

    # Double architectural sheet border
    for pad, lw in ((0.012, 1.6), (0.017, 0.7)):
        ax_b.plot(
            [pad, 1 - pad, 1 - pad, pad, pad],
            [pad, pad, 1 - pad, 1 - pad, pad],
            color=BP_CYAN, lw=lw, alpha=0.85,
        )

    # Top sheet header strip
    ax_b.text(
        0.028, 0.962,
        f"OLD MAN RIVER'S CITY — EAST ST. LOUIS, IL  |  {title}",
        color=BP_LINE, fontsize=13.5, fontweight="bold", family="monospace", va="center",
    )
    ax_b.text(
        0.028, 0.938,
        subtitle,
        color=BP_MUTED, fontsize=9.2, family="monospace", va="center",
    )
    ax_b.text(
        0.972, 0.955,
        f"SHEET {sheet_no}",
        color=BP_ACCENT, fontsize=12.0, fontweight="bold", family="monospace",
        ha="right", va="center",
    )
    ax_b.plot([0.017, 0.983], [0.922, 0.922], color=BP_CYAN, lw=0.8, alpha=0.65)

    # Bottom engineering footer bar
    ax_b.plot([0.017, 0.983], [0.052, 0.052], color=BP_CYAN, lw=0.8, alpha=0.65)
    ax_b.text(
        0.028, 0.034,
        "DESIGN BASIS: R. BUCKMINSTER FULLER (CRITICAL PATH, 1981)  |  "
        "50x50 TERRACED CRATER MEGASTRUCTURE  |  29,376 FAMILY HOMES (88,128 POP)",
        color=BP_MUTED, fontsize=8.0, family="monospace", va="center",
    )
    ax_b.text(
        0.972, 0.034,
        f"SCALE: {scale_text}   |   UNITS: METRIC / IMPERIAL",
        color=BP_CYAN, fontsize=8.2, fontweight="bold", family="monospace",
        ha="right", va="center",
    )


def _draw_dim_arrow(ax, p0, p1, label, offset=(0.0, 0.0), color=BP_ACCENT, fontsize=8.0):
    """Draw a clean architectural dimension line with extension ticks and centered label."""
    x0, y0 = p0[0] + offset[0], p0[1] + offset[1]
    x1, y1 = p1[0] + offset[0], p1[1] + offset[1]
    ax.annotate(
        "", xy=(x1, y1), xytext=(x0, y0),
        arrowprops={"arrowstyle": "<->", "color": color, "lw": 0.9},
    )
    # Extension lines from original points
    if offset != (0.0, 0.0):
        ax.plot([p0[0], x0], [p0[1], y0], color=color, lw=0.5, ls=":", alpha=0.7)
        ax.plot([p1[0], x1], [p1[1], y1], color=color, lw=0.5, ls=":", alpha=0.7)
    mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    dx, dy = x1 - x0, y1 - y0
    rot = math.degrees(math.atan2(dy, dx))
    if rot > 90 or rot < -90:
        rot += 180
    ax.text(
        mx, my, f" {label} ",
        color=color, fontsize=fontsize, fontweight="bold", family="monospace",
        ha="center", va="center", rotation=rot,
        bbox={"boxstyle": "square,pad=0.12", "facecolor": BP_BG, "edgecolor": "none"},
    )


def _draw_door_swing(ax, hinge, radius, start_deg, end_deg, color=BP_CYAN):
    """Draw a standard CAD 90-degree architectural door leaf + swing arc."""
    import numpy as np

    a0 = math.radians(start_deg)
    ax.plot(
        [hinge[0], hinge[0] + radius * math.cos(a0)],
        [hinge[1], hinge[1] + radius * math.sin(a0)],
        color=color, lw=1.1,
    )
    ths = np.linspace(math.radians(start_deg), math.radians(end_deg), 24)
    ax.plot(
        hinge[0] + radius * np.cos(ths),
        hinge[1] + radius * np.sin(ths),
        color=color, lw=0.75, ls="--", alpha=0.85,
    )


def render_master_plan_blueprint(out_path):
    """Sheet A-101: 1-Mile Site Master Plan, Radial Sectors & Transit Blueprint."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    preset = arch.get_architectural_preset()
    field = geo.WobbleField(preset["wobble"])
    ext_radii = geo.compute_level_radii(
        preset["site_radius"], preset["crater_rim_radius"],
        preset["level_count"], preset["terrace_tread_depth"], preset["radial_profile"],
    )
    int_radii = geo.compute_level_radii(
        preset["crater_rim_radius"], preset["central_floor_radius"],
        preset["interior_level_count"], preset["interior_tread_depth"], preset["radial_profile"],
    )

    fig = plt.figure(figsize=(16, 10.5), dpi=160, facecolor=BP_BG)
    _draw_title_block(
        fig,
        sheet_no="A-101",
        title="MASTER SITE PLAN & SECTOR ZONING BLUEPRINT",
        subtitle="1-MILE BASE DIAMETER (1,609.3 M)  ·  1/2-MILE GEODESIC CANOPY  ·  "
                 "50 EXT + 50 INT TERRACES  ·  6 RADIAL TRANSIT SPOKES",
        scale_text="1 : 10,000",
    )

    ax = fig.add_axes([0.04, 0.105, 0.62, 0.785], facecolor=BP_PANEL)
    ax.set_aspect("equal")
    ax.set_xlim(-980, 980)
    ax.set_ylim(-960, 960)
    ax.grid(True, color=BP_GRID_MINOR, lw=0.45, ls=":")
    ax.tick_params(colors=BP_MUTED, labelsize=7.5)
    for sp in ax.spines.values():
        sp.set_color(BP_CYAN)
        sp.set_linewidth(0.9)
    ax.set_xlabel("EAST–WEST SITE COORDINATE (METERS)", color=BP_MUTED, fontsize=8, family="monospace")
    ax.set_ylabel("NORTH–SOUTH SITE COORDINATE (METERS)", color=BP_MUTED, fontsize=8, family="monospace")

    ths = np.linspace(0, 2.0 * np.pi, 361)
    w_arr = np.array([field.factor(float(t)) for t in ths])

    # 1. Plot exterior 50 terraced rings (highlight every 5th structural ring)
    for i, r in enumerate(ext_radii):
        lw = 1.05 if (i == 0 or i == len(ext_radii) - 1 or i % 10 == 0) else 0.35
        al = 0.90 if i % 10 == 0 else 0.38
        col = BP_LINE if (i == 0 or i == len(ext_radii) - 1) else BP_CYAN
        ax.plot(r * w_arr * np.cos(ths), r * w_arr * np.sin(ths), color=col, lw=lw, alpha=al)

    # 2. Plot interior 50 civic/residential bowl rings
    for i, r in enumerate(int_radii[1:-1], start=1):
        lw = 0.85 if i % 10 == 0 else 0.28
        ax.plot(r * w_arr * np.cos(ths), r * w_arr * np.sin(ths), color=BP_GREEN, lw=lw, alpha=0.52)

    # 3. Highlight vehicular switchback ramp sector (NE quadrant 0..90 deg)
    ramp_ths = np.linspace(0, 0.5 * np.pi, 90)
    rw = np.array([field.factor(float(t)) for t in ramp_ths])
    for i in range(0, len(ext_radii), 2):
        r = ext_radii[i]
        ax.plot(r * rw * np.cos(ramp_ths), r * rw * np.sin(ramp_ths), color=BP_CORAL, lw=0.95, alpha=0.82)
    ax.text(
        470, 470, "VEHICULAR\nSWITCHBACK RAMP\nSECTOR (0°–90°)\nMAX GRADE 7.95%",
        color=BP_CORAL, fontsize=7.5, fontweight="bold", family="monospace",
        ha="center", va="center",
        bbox={"boxstyle": "round,pad=0.35", "facecolor": BP_BG, "edgecolor": BP_CORAL, "lw": 0.9},
    )

    # 4. Central park meadow, organic reflecting lagoon, footbridges & pavilion
    r_floor = preset["central_floor_radius"]
    ax.fill(r_floor * w_arr * np.cos(ths), r_floor * w_arr * np.sin(ths), color="#10362a", alpha=0.75)
    r_lagoon = r_floor * (0.44 + 0.08 * np.cos(2 * ths - 0.6) + 0.04 * np.sin(3 * ths + 0.4))
    ax.fill(r_lagoon * np.cos(ths), r_lagoon * np.sin(ths), color="#154d78", alpha=0.85)
    ax.plot(r_lagoon * np.cos(ths), r_lagoon * np.sin(ths), color=BP_CYAN, lw=1.0)
    for ang_deg in (20, 110, 200, 290):
        a = math.radians(ang_deg)
        ax.plot(
            [r_floor * 0.16 * math.cos(a), r_floor * 0.66 * math.cos(a)],
            [r_floor * 0.16 * math.sin(a), r_floor * 0.66 * math.sin(a)],
            color=BP_ACCENT, lw=1.4,
        )
    ax.add_patch(plt.Circle((0, 0), r_floor * 0.15, facecolor=BP_BG, edgecolor=BP_ACCENT, lw=1.2))

    # 5. Geodesic dome rim tension ring & 6-fold structural projection ribs
    r_rim = preset["crater_rim_radius"]
    ax.plot(r_rim * w_arr * np.cos(ths), r_rim * w_arr * np.sin(ths), color=BP_ACCENT, lw=1.8, ls="--")
    for k in range(6):
        a = math.radians(k * 60)
        ax.plot(
            [0, r_rim * field.factor(a) * math.cos(a)],
            [0, r_rim * field.factor(a) * math.sin(a)],
            color=BP_ACCENT, lw=0.65, ls=":", alpha=0.65,
        )

    # 6. Six subsurface radial rapid-transit & utility spokes + inner transit loop
    r_loop = 580.0
    ax.plot(r_loop * np.cos(ths), r_loop * np.sin(ths), color="#c084fc", lw=1.35, ls="-.")
    for ang_deg in (0, 60, 120, 180, 240, 300):
        a = math.radians(ang_deg)
        ax.plot(
            [r_floor * math.cos(a), 940 * math.cos(a)],
            [r_floor * math.sin(a), 940 * math.sin(a)],
            color="#c084fc", lw=1.1, ls="-.", alpha=0.85,
        )
        # Transit hub station nodes along the subsurface ring
        ax.plot(
            r_loop * math.cos(a), r_loop * math.sin(a),
            marker="o", markersize=5.5, color="#c084fc", markeredgecolor=BP_LINE, markeredgewidth=0.8,
        )

    # 7. Primary engineering dimension lines
    _draw_dim_arrow(ax, (-804.7, -865), (804.7, -865), "1 MILE / 1,609.3 M BASE DIA.", color=BP_ACCENT, fontsize=8.0)
    _draw_dim_arrow(ax, (-402.3, 865), (402.3, 865), "1/2 MILE / 804.7 M RIM & DOME SPAN", color=BP_CYAN, fontsize=7.8)

    # North arrow
    ax.annotate(
        "N", xy=(-870, 860), xytext=(-870, 745),
        color=BP_LINE, fontsize=11, fontweight="bold", family="monospace", ha="center",
        arrowprops={"arrowstyle": "-|>", "color": BP_ACCENT, "lw": 1.8},
    )

    # Right-hand Legend & Engineering Schedule Panel
    ax_s = fig.add_axes([0.68, 0.105, 0.29, 0.785], facecolor=BP_PANEL)
    ax_s.set_xlim(0, 1)
    ax_s.set_ylim(0, 1)
    ax_s.axis("off")
    for x0, y0, x1, y1 in ((0, 0, 1, 0), (1, 0, 1, 1), (1, 1, 0, 1), (0, 1, 0, 0)):
        ax_s.plot([x0, x1], [y0, y1], color=BP_CYAN, lw=0.9)

    ax_s.text(0.05, 0.955, "MASTER PLAN KEY & SCHEDULE", color=BP_ACCENT,
              fontsize=10.5, fontweight="bold", family="monospace")
    ax_s.plot([0.04, 0.96], [0.935, 0.935], color=BP_CYAN, lw=0.7)

    legend_items = [
        (BP_CYAN, "-", "50 Exterior Terraces (z = 0 to 152.4 m)"),
        (BP_GREEN, "-", "50 Interior Civic/Residential Tiers"),
        (BP_CORAL, "-", "Switchback Ramp Sector (7.95% max)"),
        (BP_ACCENT, "--", "Geodesic Dome Tension Ring (r = 402.3 m)"),
        ("#c084fc", "-.", "Subsurface Ring-Rail & 6 Radial Hubs"),
    ]
    y = 0.895
    for col, ls, txt in legend_items:
        ax_s.plot([0.05, 0.14], [y, y], color=col, lw=2.0, ls=ls)
        ax_s.text(0.17, y, txt, color=BP_LINE, fontsize=7.8, family="monospace", va="center")
        y -= 0.042

    ax_s.plot([0.04, 0.96], [0.665, 0.665], color=BP_CYAN, lw=0.7)
    ax_s.text(0.05, 0.635, "SITE & PROGRAM SUMMARY", color=BP_ACCENT,
              fontsize=9.8, fontweight="bold", family="monospace")

    specs = [
        ("SITE FOOTPRINT", "502.7 acres (0.785 sq mi)"),
        ("CRATER DIAMETER", "5,280 ft  (1,609.3 m)"),
        ("RIM OPENING DIA.", "2,640 ft  (804.7 m)"),
        ("RIM ELEVATION", "500 ft    (152.4 m)"),
        ("DOME APEX ELEV.", "750 ft    (228.6 m)"),
        ("EXTERIOR TIERS", "50 @ 10 ft (3.048 m) rise"),
        ("INTERIOR TIERS", "50 @ 10 ft (3.048 m) drop"),
        ("CENTRAL PARK", "17.5 acres (r = 150 m)"),
        ("TOTAL BUILT GFA", "75.52M sq ft (FAR 3.45)"),
        ("DWELLING UNITS", "29,376 family homes"),
        ("POPULATION", "88,128 residents"),
        ("OPEN TERRACES", "16.54M sf (563 sf/home)"),
        ("TRANSIT ACCESS", "< 5 min vertical/ring walk"),
    ]
    y = 0.592
    for k, v in specs:
        ax_s.text(0.05, y, k, color=BP_MUTED, fontsize=7.6, family="monospace")
        ax_s.text(0.95, y, v, color=BP_LINE, fontsize=7.6, fontweight="bold",
                  family="monospace", ha="right")
        ax_s.plot([0.05, 0.95], [y - 0.015, y - 0.015], color=BP_GRID_MINOR, lw=0.4)
        y -= 0.039

    ax_s.text(
        0.05, 0.045,
        "NOTES:\n"
        "1. Staggered terrace trees & pergolas excluded\n"
        "   from 0°-90° vehicular switchback ramp sector.\n"
        "2. All utility rings, freight & automated transit\n"
        "   run fully below grade inside the crater shell.",
        color=BP_MUTED, fontsize=7.0, family="monospace", va="bottom",
    )

    fig.savefig(out_path, dpi=160, facecolor=BP_BG)
    plt.close(fig)
    print(f"wrote: {out_path}")


def _draw_wall_rect(ax, x, y, w, h, fill=BP_WALL, edge=BP_LINE, lw=1.0):
    import matplotlib.patches as patches
    ax.add_patch(patches.Rectangle((x, y), w, h, facecolor=fill, edgecolor=edge, lw=lw))


def render_dwelling_floorplans_blueprint(out_path):
    """Sheet A-201: Detailed 1:100 Dwelling Unit Floorplans + Radial Terrace Bay Section."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.patches as patches
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=(16, 10.5), dpi=160, facecolor=BP_BG)
    _draw_title_block(
        fig,
        sheet_no="A-201",
        title="TYPICAL TERRACED DWELLING FLOORPLANS & RADIAL BAY SECTION",
        subtitle="TYPE A: 1,350 SQ FT (125.4 M²) 3-BR EXTERIOR TERRACE HOME + 563 SQ FT GARDEN  |  "
                 "TYPE B: 920 SQ FT (85.5 M²) 2-BR INTERIOR LOFT",
        scale_text="1 : 100",
    )

    # ── PANEL 1 (Left): TYPE A — 1,350 sq ft 3-BR Family Terrace Home + Private Planted Terrace ──
    # Module width = 7.5 m (24.6 ft), interior depth = 16.8 m (55.1 ft) -> 126.0 m² (~1,356 sf)
    # Plus private exterior terrace garden = 7.5 m x 7.0 m = 52.5 m² (~565 sf)
    ax1 = fig.add_axes([0.04, 0.105, 0.43, 0.785], facecolor=BP_PANEL)
    ax1.set_aspect("equal")
    ax1.set_xlim(-1.6, 9.4)
    ax1.set_ylim(-2.2, 26.2)
    ax1.grid(True, color=BP_GRID_MINOR, lw=0.45, ls=":")
    ax1.tick_params(colors=BP_MUTED, labelsize=7.5)
    for sp in ax1.spines.values():
        sp.set_color(BP_CYAN)
    ax1.set_title(
        "TYPE A — 3-BR EXTERIOR TERRACE FAMILY HOME (1,350 SF NET + 563 SF GARDEN)",
        color=BP_ACCENT, fontsize=9.2, fontweight="bold", family="monospace", pad=8,
    )
    ax1.set_xlabel("TANGENTIAL BAY WIDTH (METERS)", color=BP_MUTED, fontsize=7.8, family="monospace")
    ax1.set_ylabel("RADIAL DEPTH: REAR CORRIDOR → SUNLIT TERRACE (METERS)", color=BP_MUTED, fontsize=7.8, family="monospace")

    w_bay = 7.5
    # Sub-zones along Y:
    # [-1.5..0.0] Rear pressurized civic/transit access corridor & acoustic buffer
    # [0.0..16.8] Interior conditioned residence (126 m²)
    # [16.8..23.8] Private planted terrace garden (7.0 m deep) + parapet planter strip
    ax1.add_patch(patches.Rectangle((0, -1.5), w_bay, 1.5, facecolor="#132c52", edgecolor=BP_MUTED, lw=0.8, ls="--"))
    ax1.text(w_bay * 0.5, -0.75, "SUBSURFACE RING CORRIDOR & ELEVATOR / TRANSIT ACCESS",
             color=BP_MUTED, fontsize=6.6, family="monospace", ha="center", va="center")

    # Interior conditioned slab fill
    ax1.add_patch(patches.Rectangle((0, 0), w_bay, 16.8, facecolor="#10294a", edgecolor="none"))
    # Exterior terrace timber/travertine deck fill
    ax1.add_patch(patches.Rectangle((0, 16.8), w_bay, 5.55, facecolor="#11313a", edgecolor=BP_CYAN, lw=0.7))
    # Outer raised planted garden bed (1.45 m deep)
    ax1.add_patch(patches.Rectangle((0, 22.35), w_bay, 1.45, facecolor="#13422b", edgecolor=BP_GREEN, lw=1.2))

    # Structural radial shear party walls (0.30 m thick concrete)
    _draw_wall_rect(ax1, 0.0, 0.0, 0.30, 16.8)
    _draw_wall_rect(ax1, w_bay - 0.30, 0.0, 0.30, 16.8)
    # Rear corridor structural wall (with entry door gap x=3.1..4.2)
    _draw_wall_rect(ax1, 0.0, 0.0, 3.1, 0.28)
    _draw_wall_rect(ax1, 4.2, 0.0, 3.3, 0.28)
    _draw_door_swing(ax1, (3.1, 0.28), 1.05, 0, 90)

    # Interior partition walls (0.14 m)
    # Rear MEP / laundry / mechanical shaft (x=0.3..2.6, y=0.28..3.4)
    _draw_wall_rect(ax1, 2.5, 0.28, 0.14, 3.2, fill=BP_CYAN)
    _draw_wall_rect(ax1, 0.3, 3.40, 2.34, 0.14, fill=BP_CYAN)
    # Bath 2 + Entry mudroom (x=4.5..7.2, y=0.28..3.8)
    _draw_wall_rect(ax1, 4.5, 0.28, 0.14, 3.6, fill=BP_CYAN)
    _draw_wall_rect(ax1, 4.5, 3.74, 2.7, 0.14, fill=BP_CYAN)
    # Bedroom 2 (left mid: x=0.3..3.4, y=3.54..7.8)
    _draw_wall_rect(ax1, 3.35, 3.54, 0.14, 4.3, fill=BP_CYAN)
    _draw_wall_rect(ax1, 0.3, 7.75, 3.19, 0.14, fill=BP_CYAN)
    _draw_door_swing(ax1, (3.35, 4.3), 0.85, 90, 180)
    # Bedroom 3 / Study (right mid: x=4.5..7.2, y=3.88..8.2)
    _draw_wall_rect(ax1, 4.5, 3.88, 0.14, 4.35, fill=BP_CYAN)
    _draw_wall_rect(ax1, 4.5, 8.15, 2.7, 0.14, fill=BP_CYAN)
    _draw_door_swing(ax1, (4.64, 4.6), 0.85, 0, 90)
    # Primary Suite + En-suite Bath (left front sunlit: x=0.3..3.6, y=7.9..12.8)
    _draw_wall_rect(ax1, 3.55, 7.89, 0.14, 5.0, fill=BP_CYAN)
    _draw_wall_rect(ax1, 0.3, 12.78, 3.39, 0.14, fill=BP_CYAN)
    _draw_wall_rect(ax1, 0.3, 10.2, 1.9, 0.12, fill=BP_CYAN)
    _draw_door_swing(ax1, (3.55, 11.4), 0.85, 90, 180)

    # Kitchen island & dining cabinetry (right front-mid: x=4.8..7.0, y=9.2..12.5)
    ax1.add_patch(patches.Rectangle((6.55, 8.4), 0.65, 4.2, facecolor="none", edgecolor=BP_ACCENT, lw=0.9))
    ax1.add_patch(patches.Rectangle((4.85, 9.6), 0.95, 2.4, facecolor="none", edgecolor=BP_ACCENT, lw=0.9))

    # Full-width triple-glazed sliding glass terrace wall (y=16.8)
    ax1.plot([0.3, 7.2], [16.8, 16.8], color=BP_CYAN, lw=2.8)
    ax1.plot([0.3, 7.2], [16.92, 16.92], color=BP_LINE, lw=0.8)
    for mx in (1.7, 3.75, 5.8):
        ax1.plot([mx, mx], [16.65, 17.05], color=BP_LINE, lw=1.2)

    # Stochastic personalized cedar pergola & staggered terrace trees on garden deck
    ax1.add_patch(patches.Rectangle((0.6, 17.5), 3.6, 2.9, facecolor="none", edgecolor=BP_ACCENT, lw=0.9, ls="--"))
    for rx in (1.2, 1.8, 2.4, 3.0, 3.6):
        ax1.plot([rx, rx], [17.5, 20.4], color=BP_ACCENT, lw=0.45, alpha=0.7)
    ax1.text(2.4, 18.95, "CEDAR SHADE\nPERGOLA & PATIO", color=BP_ACCENT, fontsize=6.6,
             family="monospace", ha="center", va="center")
    # Stylized architectural plan trees in the raised planter bed
    for tx, ty, tr in ((1.3, 22.9, 1.05), (5.6, 22.7, 1.25), (6.6, 20.6, 0.75)):
        ax1.add_patch(plt.Circle((tx, ty), tr, facecolor="#1d5c38", edgecolor=BP_GREEN, lw=1.0, alpha=0.85))
        ax1.plot(tx, ty, marker="+", color=BP_LINE, markersize=4)

    # Room labels
    rooms_a = [
        (1.42, 1.85, "MEP / LAUNDRY\nHRV · 72 SF"),
        (5.85, 2.0, "BATH 2 &\nMUDROOM\n96 SF"),
        (1.85, 5.65, "BEDROOM 2\n148 SF"),
        (5.85, 6.0, "BEDROOM 3 /\nHOME OFFICE\n136 SF"),
        (1.95, 11.5, "PRIMARY\nBEDROOM\n182 SF"),
        (1.25, 9.0, "ENSUITE\n68 SF"),
        (5.7, 11.0, "KITCHEN &\nISLAND\n165 SF"),
        (3.75, 14.9, "SUNLIT LIVING & DINING PAVILION\n483 SF  ·  TRIPLE-GLAZED PANORAMA"),
        (3.75, 23.08, "RAISED PARAPET PLANTER\n& BIOSWALE (1.45 M)"),
    ]
    for rx, ry, txt in rooms_a:
        ax1.text(rx, ry, txt, color=BP_LINE, fontsize=6.2, family="monospace", ha="center", va="center")

    _draw_dim_arrow(ax1, (0, 24.8), (w_bay, 24.8), "7.50 M (24'-7\") BAY MODULE", color=BP_ACCENT, fontsize=7.4)
    _draw_dim_arrow(ax1, (8.35, 0.0), (8.35, 16.8), "16.8 M (55') INTERIOR", color=BP_CYAN, fontsize=7.2)
    _draw_dim_arrow(ax1, (8.35, 16.8), (8.35, 23.8), "7.0 M (23') GARDEN", color=BP_GREEN, fontsize=7.2)

    # ── PANEL 2 (Top Right): TYPE B — 920 sq ft 2-BR Interior Amphitheater Loft ──
    ax2 = fig.add_axes([0.50, 0.50, 0.46, 0.39], facecolor=BP_PANEL)
    ax2.set_aspect("equal")
    ax2.set_xlim(-1.0, 17.8)
    ax2.set_ylim(-1.2, 8.8)
    ax2.grid(True, color=BP_GRID_MINOR, lw=0.45, ls=":")
    ax2.tick_params(colors=BP_MUTED, labelsize=7.5)
    for sp in ax2.spines.values():
        sp.set_color(BP_CYAN)
    ax2.set_title(
        "TYPE B — 2-BR INTERIOR AMPHITHEATER LOFT (920 SF NET + 340 SF OVERLOOK)",
        color=BP_ACCENT, fontsize=9.0, fontweight="bold", family="monospace", pad=7,
    )

    # Horizontal orientation: Left (x=0..12.0) interior loft, Right (x=12.0..16.5) amphitheater balcony
    ax2.add_patch(patches.Rectangle((0, 0), 12.0, 7.1, facecolor="#10294a", edgecolor="none"))
    ax2.add_patch(patches.Rectangle((12.0, 0), 3.5, 7.1, facecolor="#11313a", edgecolor=BP_CYAN, lw=0.7))
    ax2.add_patch(patches.Rectangle((15.5, 0), 1.0, 7.1, facecolor="#13422b", edgecolor=BP_GREEN, lw=1.1))
    _draw_wall_rect(ax2, 0.0, 0.0, 12.0, 0.26)
    _draw_wall_rect(ax2, 0.0, 6.84, 12.0, 0.26)
    _draw_wall_rect(ax2, 0.0, 0.0, 0.26, 2.7)
    _draw_wall_rect(ax2, 0.0, 3.8, 0.26, 3.3)
    _draw_door_swing(ax2, (0.26, 2.7), 1.0, 0, 90)
    # Interior rooms
    _draw_wall_rect(ax2, 4.2, 0.26, 0.14, 3.0, fill=BP_CYAN)
    _draw_wall_rect(ax2, 0.26, 3.2, 4.08, 0.14, fill=BP_CYAN)
    _draw_wall_rect(ax2, 4.2, 4.0, 0.14, 2.84, fill=BP_CYAN)
    _draw_wall_rect(ax2, 4.2, 4.0, 3.6, 0.14, fill=BP_CYAN)
    _draw_wall_rect(ax2, 7.7, 4.0, 0.14, 2.84, fill=BP_CYAN)
    ax2.plot([12.0, 12.0], [0.26, 6.84], color=BP_CYAN, lw=2.6)
    for ty in (1.4, 5.4):
        ax2.add_patch(plt.Circle((15.95, ty), 0.72, facecolor="#1d5c38", edgecolor=BP_GREEN, lw=0.9))

    for rx, ry, txt in (
        (2.2, 1.7, "BATH & MEP\n115 SF"),
        (2.2, 5.2, "BEDROOM 2 /\nSTUDIO\n155 SF"),
        (6.0, 5.45, "PRIMARY\nBEDROOM\n180 SF"),
        (8.6, 2.1, "OPEN LIVING / KITCHEN\n470 SF\nCENTRAL PARK & DOME VIEW"),
        (13.7, 3.55, "AMPHITHEATER\nTERRACE\n340 SF"),
    ):
        ax2.text(rx, ry, txt, color=BP_LINE, fontsize=6.8, family="monospace", ha="center", va="center")
    _draw_dim_arrow(ax2, (0, 7.85), (12.0, 7.85), "12.0 M (39'-4\") LOFT DEPTH", color=BP_CYAN, fontsize=7.2)
    _draw_dim_arrow(ax2, (12.0, 7.85), (16.5, 7.85), "4.5 M BALCONY", color=BP_GREEN, fontsize=7.0)

    # ── PANEL 3 (Bottom Right): 1:100 Stepped Radial Terrace Bay Cross-Section ──
    ax3 = fig.add_axes([0.50, 0.105, 0.46, 0.34], facecolor=BP_PANEL)
    ax3.set_aspect("equal")
    ax3.set_xlim(-1.0, 27.0)
    ax3.set_ylim(-1.2, 10.6)
    ax3.grid(True, color=BP_GRID_MINOR, lw=0.45, ls=":")
    ax3.tick_params(colors=BP_MUTED, labelsize=7.5)
    for sp in ax3.spines.values():
        sp.set_color(BP_CYAN)
    ax3.set_title(
        "RADIAL TERRACE STEP DETAIL — 3 CONSECUTIVE 10-FT (3.048 M) TIERS (SECTION A-A)",
        color=BP_ACCENT, fontsize=9.0, fontweight="bold", family="monospace", pad=7,
    )
    ax3.set_xlabel("RADIAL SECTION DISTANCE (METERS)", color=BP_MUTED, fontsize=7.5, family="monospace")
    ax3.set_ylabel("ELEV. (M)", color=BP_MUTED, fontsize=7.5, family="monospace")

    # Draw 3 stepped structural post-tensioned slabs & apartments
    step_x, step_z = 8.05, 3.048
    for tier in range(3):
        x0 = tier * step_x
        z0 = tier * step_z
        # Concrete floor slab (0.35 m thick) extending into terrace deck
        _draw_wall_rect(ax3, x0, z0, 15.5, 0.35, fill="#244a75", edge=BP_LINE, lw=0.9)
        # Apartment volume above slab (up to next slab)
        ax3.add_patch(
            patches.Rectangle((x0, z0 + 0.35), 8.2, step_z - 0.35, facecolor="#122e52", edgecolor=BP_CYAN, lw=0.7)
        )
        # Triple-glazed curtain wall facade
        ax3.plot([x0 + 8.2, x0 + 8.2], [z0 + 0.35, z0 + step_z], color=BP_CYAN, lw=2.2)
        # Raised planted parapet & stylized section tree on the open terrace deck
        _draw_wall_rect(ax3, x0 + 13.8, z0 + 0.35, 1.45, 0.65, fill="#164e32", edge=BP_GREEN, lw=0.9)
        ax3.plot([x0 + 14.5, x0 + 14.5], [z0 + 1.0, z0 + 2.3], color=BP_ACCENT, lw=1.3)
        ax3.add_patch(plt.Circle((x0 + 14.5, z0 + 2.7), 0.85, facecolor="#1d5c38", edgecolor=BP_GREEN, lw=0.9, alpha=0.85))
        # Cedar pergola on middle tier
        if tier == 1:
            ax3.plot([x0 + 9.2, x0 + 9.2, x0 + 12.4, x0 + 12.4],
                     [z0 + 0.35, z0 + 2.65, z0 + 2.65, z0 + 0.35], color=BP_ACCENT, lw=1.1)
            ax3.text(x0 + 10.8, z0 + 1.55, "PERGOLA", color=BP_ACCENT, fontsize=6.4, family="monospace", ha="center")
        ax3.text(x0 + 4.1, z0 + 1.75, f"TIER N+{tier}\nRESIDENTIAL\n(10' / 3.05 M)",
                 color=BP_LINE, fontsize=6.6, family="monospace", ha="center", va="center")

    _draw_dim_arrow(ax3, (8.2, -0.55), (15.5, -0.55), "7.3 M SUNLIT TERRACE", color=BP_GREEN, fontsize=7.0)
    _draw_dim_arrow(ax3, (-0.35, 0.0), (-0.35, 3.048), "3.05 M", color=BP_ACCENT, fontsize=6.8)

    fig.savefig(out_path, dpi=160, facecolor=BP_BG)
    plt.close(fig)
    print(f"wrote: {out_path}")


def render_structural_sector_blueprint(out_path):
    """Sheet S-301: 15-Degree Pie-Slice Structural Grid, MEP Core & Phased Construction."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    fig = plt.figure(figsize=(16, 10.5), dpi=160, facecolor=BP_BG)
    _draw_title_block(
        fig,
        sheet_no="S-301",
        title="15° RADIAL STRUCTURAL SECTOR, SUBSURFACE CORE & PHASED BUILDOUT",
        subtitle="MODULAR RADIAL SHEAR-WALL SYSTEM  ·  GEODESIC DOME TENSION RING  ·  "
                 "8-PHASE PIE-SLICE CONSTRUCTION SEQUENCE (DE-RISKS UPFRONT CAPEX)",
        scale_text="1 : 4,000 / SCHEMATIC",
    )

    # ── LEFT PANEL: 15-Degree Radial Structural Sector Plan ──
    ax1 = fig.add_axes([0.04, 0.08, 0.50, 0.81], facecolor=BP_PANEL)
    ax1.set_aspect("equal")
    ax1.set_xlim(95, 865)
    ax1.set_ylim(-145, 145)
    ax1.grid(True, color=BP_GRID_MINOR, lw=0.45, ls=":")
    ax1.tick_params(colors=BP_MUTED, labelsize=7.5)
    for sp in ax1.spines.values():
        sp.set_color(BP_CYAN)
    ax1.set_title(
        "TYPICAL 15° STRUCTURAL PIE-SLICE (1/24TH OF CRATER = ~1,224 HOMES)",
        color=BP_ACCENT, fontsize=9.2, fontweight="bold", family="monospace", pad=8,
    )
    ax1.set_xlabel("RADIAL DISTANCE FROM CRATER CENTER (METERS)", color=BP_MUTED, fontsize=8, family="monospace")
    ax1.set_ylabel("TANGENTIAL OFFSET (METERS)", color=BP_MUTED, fontsize=8, family="monospace")

    half_ang = math.radians(7.5)
    # Draw radial shear-wall structural grid lines (subdivide 15 deg into 12 bays at outer rim)
    for k in range(-6, 7):
        ang = (k / 6.0) * half_ang
        r_start = 150.0 if k in (-6, 0, 6) else (402.3 if k % 2 == 0 else 560.0)
        lw = 1.6 if k in (-6, 6) else (1.0 if k == 0 else 0.55)
        col = BP_ACCENT if k in (-6, 6) else BP_CYAN
        ax1.plot(
            [r_start * math.cos(ang), 804.7 * math.cos(ang)],
            [r_start * math.sin(ang), 804.7 * math.sin(ang)],
            color=col, lw=lw, alpha=0.88,
        )

    # Concentric structural transfer rings (every 5 tiers)
    ths = np.linspace(-half_ang, half_ang, 40)
    for r in np.linspace(150.0, 402.3, 11):
        ax1.plot(r * np.cos(ths), r * np.sin(ths), color=BP_GREEN, lw=0.65, alpha=0.7)
    for r in np.linspace(402.3, 804.7, 11):
        ax1.plot(r * np.cos(ths), r * np.sin(ths), color=BP_LINE, lw=0.65, alpha=0.65)

    # Highlight key structural & utility rings
    for r, col, lw, ls, lbl, y_off in (
        (150.0, BP_GREEN, 1.8, "-", "CENTRAL PARK EDGE\nr = 150 m (z=0)", -48),
        (402.3, BP_ACCENT, 2.6, "--", "GEODESIC DOME\nTENSION RING\nr = 402.3 m (z=152.4 m)", 78),
        (580.0, "#c084fc", 2.2, "-.", "SUBSURFACE RING-RAIL\n& DISTRICT MEP LOOP", -96),
        (804.7, BP_CORAL, 2.2, "-", "ALLUVIAL DEEP-PILE\nFLOOD LEVEE RING\nr = 804.7 m", 118),
    ):
        ax1.plot(r * np.cos(ths), r * np.sin(ths), color=col, lw=lw, ls=ls)
        ax1.annotate(
            lbl, xy=(r, 0), xytext=(r, y_off),
            color=col, fontsize=7.2, fontweight="bold", family="monospace", ha="center", va="center",
            arrowprops={"arrowstyle": "->", "color": col, "lw": 0.9},
            bbox={"boxstyle": "round,pad=0.25", "facecolor": BP_BG, "edgecolor": col, "lw": 0.75},
        )

    ax1.text(280, 0, "INTERIOR\nCIVIC BOWL\n50 TIERS", color=BP_GREEN, fontsize=8.0,
             fontweight="bold", family="monospace", ha="center", va="center",
             bbox={"boxstyle": "square,pad=0.2", "facecolor": BP_BG, "edgecolor": "none"})
    ax1.text(685, 0, "EXTERIOR\nRESIDENTIAL\nTERRACES\n50 TIERS", color=BP_LINE, fontsize=8.0,
             fontweight="bold", family="monospace", ha="center", va="center",
             bbox={"boxstyle": "square,pad=0.2", "facecolor": BP_BG, "edgecolor": "none"})

    # ── TOP RIGHT PANEL: 8-Phase Pie-Slice Phased Buildout Diagram ──
    ax2 = fig.add_axes([0.57, 0.50, 0.39, 0.39], facecolor=BP_PANEL)
    ax2.set_aspect("equal")
    ax2.set_xlim(-1.35, 1.35)
    ax2.set_ylim(-1.18, 1.18)
    ax2.axis("off")
    ax2.set_title(
        "PHASED PIE-SLICE BUILDOUT (8 PHASES × 45° = 3,672 HOMES / PHASE)",
        color=BP_ACCENT, fontsize=8.8, fontweight="bold", family="monospace", pad=6,
    )

    phase_colors = [
        "#38bdf8", "#4ade80", "#facc15", "#fb923c",
        "#c084fc", "#2dd4bf", "#f472b6", "#60a5fa",
    ]
    for p in range(8):
        a0 = math.radians(p * 45.0)
        a1 = math.radians((p + 1) * 45.0)
        ts = np.linspace(a0, a1, 30)
        xs = np.concatenate([[0.25 * math.cos(a0)], 1.0 * np.cos(ts), [0.25 * math.cos(a1)], 0.25 * np.cos(ts[::-1])])
        ys = np.concatenate([[0.25 * math.sin(a0)], 1.0 * np.sin(ts), [0.25 * math.sin(a1)], 0.25 * np.sin(ts[::-1])])
        ax2.fill(xs, ys, facecolor=phase_colors[p], alpha=0.26, edgecolor=phase_colors[p], lw=1.2)
        am = 0.5 * (a0 + a1)
        ax2.text(
            0.66 * math.cos(am), 0.66 * math.sin(am),
            f"P{p + 1}\nYr {p * 2 + 1}–{p * 2 + 3}",
            color=BP_LINE, fontsize=7.4, fontweight="bold", family="monospace", ha="center", va="center",
        )
    ax2.add_patch(plt.Circle((0, 0), 0.25, facecolor=BP_BG, edgecolor=BP_GREEN, lw=1.2))
    ax2.text(0, 0, "PARK &\nLAGOON", color=BP_GREEN, fontsize=6.6, fontweight="bold",
             family="monospace", ha="center", va="center")
    ax2.text(0, -1.12, "FINAL PHASE: 1/2-MILE GEODESIC DOME CLOSURE AFTER RING COMPLETION",
             color=BP_ACCENT, fontsize=7.2, fontweight="bold", family="monospace", ha="center")

    # ── BOTTOM RIGHT PANEL: Structural & Subsurface Systems Spec Table ──
    ax3 = fig.add_axes([0.57, 0.08, 0.39, 0.37], facecolor=BP_PANEL)
    ax3.set_xlim(0, 1)
    ax3.set_ylim(0, 1)
    ax3.axis("off")
    for x0, y0, x1, y1 in ((0, 0, 1, 0), (1, 0, 1, 1), (1, 1, 0, 1), (0, 1, 0, 0)):
        ax3.plot([x0, x1], [y0, y1], color=BP_CYAN, lw=0.9)

    ax3.text(0.04, 0.90, "STRUCTURAL & INFRASTRUCTURE SPECIFICATIONS", color=BP_ACCENT,
             fontsize=9.2, fontweight="bold", family="monospace")
    ax3.plot([0.03, 0.97], [0.85, 0.85], color=BP_CYAN, lw=0.7)

    rows = [
        ("PRIMARY FRAME", "Radial post-tensioned concrete shear walls @ 7.5 m"),
        ("FOUNDATION", "Deep alluvial driven piles + flood levee (+6 m)"),
        ("DOME CANOPY", "6-fold triangulated steel space-frame (16,857 t)"),
        ("GLAZING SKIN", "Triple-layer ETFE pneumatic cushions (5.67M sf)"),
        ("TRANSIT CORE", "Automated subsurface ring-rail + 6 vertical cores"),
        ("THERMAL / MEP", "Closed-loop geothermal borefield + heat recovery"),
        ("STORMWATER", "Terrace bioswales -> 17.5-ac central lagoon cistern"),
        ("PHASED CAPEX", "~$3.7B per 45° pie-slice (3,672 homes + civic)"),
    ]
    y = 0.77
    for k, v in rows:
        ax3.text(0.04, y, k, color=BP_MUTED, fontsize=7.4, fontweight="bold", family="monospace")
        ax3.text(0.32, y, v, color=BP_LINE, fontsize=7.4, family="monospace")
        ax3.plot([0.04, 0.96], [y - 0.025, y - 0.025], color=BP_GRID_MINOR, lw=0.45)
        y -= 0.095

    fig.savefig(out_path, dpi=160, facecolor=BP_BG)
    plt.close(fig)
    print(f"wrote: {out_path}")


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    out_dir = args[0] if args else os.path.join(preset_mod.OUTPUT_DIR, "renders")
    os.makedirs(out_dir, exist_ok=True)

    p1 = os.path.join(out_dir, "11_blueprint_master_plan.png")
    p2 = os.path.join(out_dir, "12_blueprint_dwelling_floorplans.png")
    p3 = os.path.join(out_dir, "13_blueprint_structural_sector.png")
    render_master_plan_blueprint(p1)
    render_dwelling_floorplans_blueprint(p2)
    render_structural_sector_blueprint(p3)
    return [p1, p2, p3]


if __name__ == "__main__":
    main()
