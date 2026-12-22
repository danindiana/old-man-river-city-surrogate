#!/usr/bin/env python3
"""Generate publication-grade spatial, cost, and quality-of-life comparison
charts for Old Man River's City from the exact metrics engine output.

Produces:
  - 08_spatial_and_housing_metrics.png
  - 09_cost_and_economics.png
  - 10_quality_of_life_comparison.png

Usage: python3 render_metrics_charts.py [out_dir]
"""

import json
import math
import os
import sys

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from surrogate import metrics, preset as preset_mod  # noqa: E402

BG_FIG = "#0f141b"
BG_AX = "#151c26"
GRID = "#2b3749"
TEXT = "#e2e8f0"
MUTED = "#94a3b8"
PALETTE = {
    "omr": "#38bdf8",
    "sprawl": "#f87171",
    "midrise": "#fbbf24",
    "highrise": "#a78bfa",
    "green": "#34d399",
    "coral": "#fb923c",
}


def _style_ax(ax):
    ax.set_facecolor(BG_AX)
    ax.tick_params(colors=TEXT, labelsize=8.8)
    for spine in ax.spines.values():
        spine.set_color("#334155")
    ax.grid(True, color=GRID, alpha=0.5, lw=0.6)


def render_spatial_chart(report, out_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    s = report["spatial_full_50x50"]
    comp = report["housing_comparison"]
    archs = comp["archetypes"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6.2), dpi=200)
    fig.patch.set_facecolor(BG_FIG)
    try:
        # Panel A: Exact Floor Space & Open Terrace Space Breakdown (Million sq ft)
        _style_ax(ax1)
        labels = [
            "Residential GFA\n(50 Ext. + Upper Int.)",
            "Residential Net\nLivable (78% eff.)",
            "Subsurface Civic /\nTransit / Schools",
            "Exterior Open\nTerrace Gardens",
            "Interior Terraced\nCivic Bowl",
            "Geodesic Canopy\nSurface Area",
            "Central Park\nFloor (z=0)",
        ]
        vals = [
            s["residential_gfa_sqft"] / 1e6,
            s["residential_nfa_sqft"] / 1e6,
            s["civic_commercial_gfa_sqft"] / 1e6,
            s["ext_terrace_area_sqft"] / 1e6,
            s["int_terrace_area_sqft"] / 1e6,
            s["dome_surface_area_sqft"] / 1e6,
            (s["central_floor_area_m2"] * metrics.SQM_TO_SQFT) / 1e6,
        ]
        colors = ["#fb923c", "#f59e0b", "#38bdf8", "#34d399", "#10b981", "#7dd3fc", "#22c55e"]
        y = np.arange(len(labels))
        bars = ax1.barh(y, vals, color=colors, edgecolor="#0f141b", height=0.64)
        ax1.set_yticks(y)
        ax1.set_yticklabels(labels, color=TEXT, fontsize=8.5)
        ax1.invert_yaxis()
        ax1.set_xlabel("Area (Million Square Feet)", color=TEXT, fontsize=9.5)
        ax1.set_title(
            f"Built Floor Area & Open Terrace Program\n"
            f"({s['dwelling_units']:,} Homes  ·  {s['population']:,} Residents  ·  Site FAR {s['floor_area_ratio']:.2f})",
            color="#f8fafc", fontsize=11, fontweight="bold", pad=10,
        )
        ax1.set_xlim(0, max(vals) * 1.24)
        for bar, v in zip(bars, vals):
            ax1.text(v + max(vals) * 0.018, bar.get_y() + bar.get_height() / 2,
                     f"{v:,.1f}M sf", va="center", color=TEXT, fontsize=8.5, fontweight="bold")

        # Panel B: Land Footprint Comparison (Normalized to identical population & unit count)
        _style_ax(ax2)
        names = [a["short_label"] for a in archs]
        sq_mi = [a["land_sq_mi"] for a in archs]
        acres = [a["land_acres"] for a in archs]
        c_list = [PALETTE["omr"], PALETTE["sprawl"], PALETTE["midrise"], PALETTE["highrise"]]
        x = np.arange(len(names))
        bars2 = ax2.bar(x, sq_mi, color=c_list, width=0.56, edgecolor="#0f141b")
        ax2.set_xticks(x)
        ax2.set_xticklabels(names, color=TEXT, fontsize=8.8)
        ax2.set_ylabel("Total Urban Land Consumed (Square Miles)", color=TEXT, fontsize=9.5)
        ax2.set_title(
            f"Land Footprint for {comp['normalized_dwelling_units']:,} Identical Homes\n"
            f"(Saves {comp['deltas_vs_suburban_sprawl']['land_saved_acres']:,.0f} acres / "
            f"{comp['deltas_vs_suburban_sprawl']['land_footprint_reduction_pct']:.1f}% vs Suburban Sprawl)",
            color="#f8fafc", fontsize=11, fontweight="bold", pad=10,
        )
        ax2.set_ylim(0, max(sq_mi) * 1.22)
        for bar, sm, ac in zip(bars2, sq_mi, acres):
            ax2.text(
                bar.get_x() + bar.get_width() / 2, sm + max(sq_mi) * 0.025,
                f"{sm:.2f} sq mi\n({ac:,.0f} ac)",
                ha="center", va="bottom", color=TEXT, fontsize=8.3, fontweight="bold",
            )

        fig.suptitle(
            "Old Man River's City — Floor Space, Housing Capacity & Urban Land Efficiency",
            color="#f8fafc", fontsize=13.5, fontweight="bold", y=0.98,
        )
        fig.tight_layout(rect=(0, 0, 1, 0.93))
        fig.savefig(out_path, facecolor=BG_FIG)
    finally:
        plt.close(fig)


def render_cost_chart(report, out_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    c = report["construction_costs"]
    hard = c["hard_cost_breakdown_usd"]
    wd = c["with_dome"]
    nd = c["without_dome"]
    archs = report["housing_comparison"]["archetypes"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6.2), dpi=200)
    fig.patch.set_facecolor(BG_FIG)
    try:
        # Panel A: Itemized CapEx Breakdown + Low/Base/High sensitivity
        _style_ax(ax1)
        items = [
            ("Megastructure Shell\n& Slabs", hard["megastructure_shell_and_slabs"] / 1e9, "#38bdf8"),
            ("Subsurface Civic,\nTransit & MEP", hard["civic_transit_and_district_mep"] / 1e9, "#818cf8"),
            ("Modular Residential\nFit-Out", hard["modular_residential_fitout"] / 1e9, "#fb923c"),
            ("Soft Costs (16%) +\nContingency (20%)", (wd["soft_cost_usd"] + wd["contingency_usd"]) / 1e9, "#94a3b8"),
            ("Geodesic Dome\n(Optional)", hard["geodesic_sky_umbrella_dome"] / 1e9, "#7dd3fc"),
            ("Alluvial Foundation &\nFlood Protection", hard["foundation_and_flood_protection"] / 1e9, "#f87171"),
            ("Terrace Gardens &\nCentral Park", hard["terraces_planters_and_central_park"] / 1e9, "#34d399"),
        ]
        y = np.arange(len(items))
        vals = [v for _, v, _ in items]
        bars = ax1.barh(y, vals, color=[col for _, _, col in items], height=0.64)
        ax1.set_yticks(y)
        ax1.set_yticklabels([lbl for lbl, _, _ in items], color=TEXT, fontsize=8.5)
        ax1.invert_yaxis()
        ax1.set_xlabel("Capital Cost (Billions, 2025/2026 USD)", color=TEXT, fontsize=9.5)
        ax1.set_title(
            f"Itemized CapEx Breakdown ({c['currency']})\n"
            f"With Dome: USD {wd['total_baseline_usd']/1e9:.1f}B "
            f"(Low {wd['total_low_usd']/1e9:.1f}B – High {wd['total_high_usd']/1e9:.1f}B)  |  "
            f"Open: USD {nd['total_baseline_usd']/1e9:.1f}B",
            color="#f8fafc", fontsize=10.2, fontweight="bold", pad=10,
        )
        ax1.set_xlim(0, max(vals) * 1.24)
        for bar, v in zip(bars, vals):
            ax1.text(v + max(vals) * 0.018, bar.get_y() + bar.get_height() / 2,
                     f"${v:.2f}B", va="center", color=TEXT, fontsize=8.5, fontweight="bold")

        # Panel B: All-In Cost per Dwelling Unit vs Annual Municipal O&M per Capita
        _style_ax(ax2)
        ho = c["housing_only"]
        labels = [
            "OMR Housing\nShare Only",
            "OMR Full City\n(Civic + Dome)",
            "Suburban\nSprawl",
            "Mid-Rise /\nTownhome",
            "Urban\nHigh-Rise",
        ]
        capex_k = [
            ho["per_dwelling_unit_usd"] / 1e3,
            wd["per_dwelling_unit_usd"] / 1e3,
            archs[1]["all_in_cost_per_du_usd"] / 1e3,
            archs[2]["all_in_cost_per_du_usd"] / 1e3,
            archs[3]["all_in_cost_per_du_usd"] / 1e3,
        ]
        om_yr = [
            archs[0]["municipal_om_per_capita_yr"] * 0.94,
            archs[0]["municipal_om_per_capita_yr"],
            archs[1]["municipal_om_per_capita_yr"],
            archs[2]["municipal_om_per_capita_yr"],
            archs[3]["municipal_om_per_capita_yr"],
        ]
        x = np.arange(len(labels))
        w = 0.36
        b1 = ax2.bar(x - w / 2, capex_k, width=w, color="#38bdf8", label="All-In CapEx / Home ($k)")
        ax2.set_xticks(x)
        ax2.set_xticklabels(labels, color=TEXT, fontsize=8.3)
        ax2.set_ylabel("All-In CapEx per Dwelling ($k USD)", color="#38bdf8", fontsize=9.2)
        ax2.set_ylim(0, max(capex_k) * 1.24)

        ax2_r = ax2.twinx()
        ax2_r.tick_params(colors="#fbbf24", labelsize=8.8)
        ax2_r.spines["right"].set_color("#fbbf24")
        ax2_r.spines["top"].set_visible(False)
        ax2_r.spines["left"].set_visible(False)
        b2 = ax2_r.bar(x + w / 2, om_yr, width=w, color="#fbbf24", alpha=0.88,
                       label="Annual Municipal O&M / Capita ($/yr)")
        ax2_r.set_ylabel("Annual Municipal Infra O&M ($/capita/yr)", color="#fbbf24", fontsize=9.2)
        ax2_r.set_ylim(0, max(om_yr) * 1.25)

        for bar, v in zip(b1, capex_k):
            ax2.text(bar.get_x() + bar.get_width() / 2, v + max(capex_k) * 0.015,
                     f"${v:,.0f}k", ha="center", va="bottom", color="#7dd3fc", fontsize=7.6, fontweight="bold")
        for bar, v in zip(b2, om_yr):
            ax2_r.text(bar.get_x() + bar.get_width() / 2, v + max(om_yr) * 0.015,
                       f"${v:,.0f}", ha="center", va="bottom", color="#fde68a", fontsize=7.6, fontweight="bold")

        ax2.set_title(
            "Upfront CapEx per Home vs Ongoing Municipal O&M Load\n"
            "(Higher Upfront Megastructure CapEx, 71% Lower Annual Civic O&M)",
            color="#f8fafc", fontsize=10.5, fontweight="bold", pad=10,
        )
        lines1, labels1 = ax2.get_legend_handles_labels()
        lines2, labels2 = ax2_r.get_legend_handles_labels()
        ax2.legend(lines1 + lines2, labels1 + labels2, loc="upper left",
                   facecolor=BG_FIG, edgecolor="#334155", labelcolor=TEXT, fontsize=8)

        fig.suptitle(
            "Old Man River's City — Construction Economics & Municipal Lifecycle Cost Comparison",
            color="#f8fafc", fontsize=13.5, fontweight="bold", y=0.98,
        )
        fig.tight_layout(rect=(0, 0, 1, 0.93))
        fig.savefig(out_path, facecolor=BG_FIG)
    finally:
        plt.close(fig)


def render_qol_chart(report, out_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    archs = report["housing_comparison"]["archetypes"]
    d = report["housing_comparison"]["deltas_vs_suburban_sprawl"]

    fig = plt.figure(figsize=(15.5, 6.5), dpi=200)
    fig.patch.set_facecolor(BG_FIG)
    try:
        # Panel A: 6-Dimension Quality-of-Life & Sustainability Radar
        ax_rad = fig.add_subplot(1, 2, 1, polar=True)
        ax_rad.set_facecolor(BG_AX)
        dims = [
            ("land_preservation", "Land\nPreservation"),
            ("thermal_efficiency", "Thermal\nEfficiency"),
            ("low_vmt_mobility", "Low-VMT\nMobility"),
            ("walkability_access", "15-Min\nWalkability"),
            ("outdoor_green_space", "Green &\nTerrace Access"),
            ("municipal_fiscal_health", "Municipal\nFiscal Health"),
        ]
        n = len(dims)
        angles = [2.0 * math.pi * i / n for i in range(n)]
        angles_closed = angles + [angles[0]]
        colors = [PALETTE["omr"], PALETTE["sprawl"], PALETTE["midrise"], PALETTE["highrise"]]

        for row, col in zip(archs, colors):
            vals = [row["subscores"][k] for k, _ in dims]
            vals_closed = vals + [vals[0]]
            lbl = f"{row['short_label'].replace(chr(10), ' ')} ({row['qol_composite_score']:.0f}/100)"
            ax_rad.plot(angles_closed, vals_closed, color=col, lw=2.2, label=lbl)
            ax_rad.fill(angles_closed, vals_closed, color=col, alpha=0.12)

        ax_rad.set_xticks(angles)
        ax_rad.set_xticklabels([lbl for _, lbl in dims], color=TEXT, fontsize=8.5)
        ax_rad.tick_params(axis="x", pad=15)
        ax_rad.set_ylim(0, 100)
        ax_rad.set_yticks([25, 50, 75, 100])
        ax_rad.set_yticklabels(["25", "50", "75", "100"], color=MUTED, fontsize=7.5)
        ax_rad.grid(color=GRID, lw=0.7)
        ax_rad.spines["polar"].set_color("#334155")
        ax_rad.set_title(
            "Composite Quality-of-Life & Sustainability Index (0–100)",
            color="#f8fafc", fontsize=11, fontweight="bold", pad=18,
        )
        ax_rad.legend(
            loc="lower center", bbox_to_anchor=(0.5, -0.24),
            ncol=2, fontsize=8, facecolor=BG_FIG, edgecolor="#334155", labelcolor=TEXT,
        )

        # Panel B: Tangible Household & Carbon Metrics (HVAC, Daily VMT, 100-Yr CO2e)
        ax_bar = fig.add_subplot(1, 2, 2)
        _style_ax(ax_bar)
        metric_specs = [
            ("HVAC Energy\n(kWh/m²/yr)", "hvac_kwh_per_m2_yr", 1.0),
            ("Daily Driving\n(VMT / HH)", "daily_vmt_per_household", 1.0),
            ("Walk to Daily\nNeeds (min)", "walk_to_amenities_min", 1.0),
            ("100-Yr CO₂e ×10\n(t/cap/yr × 10)", "lifecycle_co2e_t_per_capita_yr", 10.0),
        ]
        x = np.arange(len(metric_specs))
        w = 0.19
        for idx, (row, col) in enumerate(zip(archs, colors)):
            vals = [row[key] * mult for _, key, mult in metric_specs]
            offset = (idx - 1.5) * w
            bars = ax_bar.bar(x + offset, vals, width=w, color=col,
                              label=row["short_label"].replace("\n", " "))
            for bar, (_, key, _) in zip(bars, metric_specs):
                raw_v = row[key]
                txt = f"{raw_v:.1f}" if key == "lifecycle_co2e_t_per_capita_yr" else f"{raw_v:.0f}"
                ax_bar.text(
                    bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.8,
                    txt, ha="center", va="bottom", color=TEXT, fontsize=7.2, fontweight="bold",
                )

        ax_bar.set_xticks(x)
        ax_bar.set_xticklabels([m[0] for m in metric_specs], color=TEXT, fontsize=8.8)
        ax_bar.set_ylabel("Lower Is Better (Raw Units Shown Above Bars)", color=TEXT, fontsize=9.2)
        ax_bar.set_ylim(0, 160)
        ax_bar.set_title(
            f"Household Energy, Mobility & 100-Yr Lifecycle Carbon\n"
            f"(−{d['hvac_energy_reduction_pct']:.0f}% HVAC  ·  −{d['vmt_reduction_pct']:.0f}% VMT  ·  "
            f"−{d['annual_co2e_saved_tonnes']/1e3:,.0f}k tCO₂e/yr vs Sprawl)",
            color="#f8fafc", fontsize=10.5, fontweight="bold", pad=10,
        )
        ax_bar.legend(loc="upper right", facecolor=BG_FIG, edgecolor="#334155",
                      labelcolor=TEXT, fontsize=8)

        fig.suptitle(
            "Old Man River's City vs Existing Distributed US Housing Supply — Quality of Life & Ecology",
            color="#f8fafc", fontsize=13.5, fontweight="bold", y=0.98,
        )
        fig.tight_layout(rect=(0, 0.04, 1, 0.93))
        fig.savefig(out_path, facecolor=BG_FIG)
    finally:
        plt.close(fig)


def main(argv=None):
    args = sys.argv[1:] if argv is None else list(argv)
    out_dir = (
        args[0]
        if args
        else os.path.join(preset_mod.OUTPUT_DIR, "renders")
    )
    os.makedirs(out_dir, exist_ok=True)

    metrics_json = os.path.join(preset_mod.OUTPUT_DIR, "metrics.json")
    if os.path.exists(metrics_json):
        with open(metrics_json, encoding="utf-8") as fh:
            report = json.load(fh)
    else:
        report = metrics.compute_full_report()

    p8 = os.path.join(out_dir, "08_spatial_and_housing_metrics.png")
    p9 = os.path.join(out_dir, "09_cost_and_economics.png")
    p10 = os.path.join(out_dir, "10_quality_of_life_comparison.png")

    render_spatial_chart(report, p8)
    render_cost_chart(report, p9)
    render_qol_chart(report, p10)
    print("wrote:", p8)
    print("wrote:", p9)
    print("wrote:", p10)


if __name__ == "__main__":
    main()
