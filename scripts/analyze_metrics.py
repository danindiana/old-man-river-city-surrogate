#!/usr/bin/env python3
"""Compute and export the full Old Man River's City spatial, construction-cost,
and quality-of-life comparison report (JSON + human-readable Markdown).

Usage:
  python3 analyze_metrics.py [output_json] [output_md]
"""

import json
import os
import sys

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from surrogate import metrics, preset as preset_mod  # noqa: E402


def _fmt_usd_b(val):
    return f"${val / 1e9:,.2f}B"


def _fmt_usd_k(val):
    return f"${val / 1e3:,.0f}k"


def format_markdown_report(report):
    s = report["spatial_full_50x50"]
    sb = report["spatial_option_b_50x12"]
    c = report["construction_costs"]
    comp = report["housing_comparison"]
    d = comp["deltas_vs_suburban_sprawl"]
    a = report["assumptions"]

    lines = [
        "# Old Man River's City — Engineering, Floor Space, Cost & Quality-of-Life Analysis",
        "",
        "All geometric quantities below are integrated directly from the 3D surrogate model",
        "(`1-mile` / `1,609.3 m` base diameter, `1/2-mile` / `804.7 m` crater rim opening,",
        "`500 ft` / `152.4 m` elevation, `50` exterior terraces at `10 ft` / `3.048 m` steps).",
        "",
        "## 1. Exact Spatial & Floor-Space Metrics",
        "",
        "| Metric | Full Fuller (50×50) | Option B Diagnostic (50×12) | Notes |",
        "|---|---:|---:|---|",
        f"| Site Footprint | {s['site_footprint_acres']:,.1f} acres ({s['site_footprint_sq_mi']:.3f} sq mi) | {sb['site_footprint_acres']:,.1f} acres | 1-mile circular base (`{s['site_footprint_m2']/1e6:.3f} km²`) |",
        f"| Exterior Open Terrace Area | {s['ext_terrace_area_sqft']/1e6:,.2f}M sq ft ({s['ext_terrace_acres']:,.1f} ac) | {sb['ext_terrace_area_sqft']/1e6:,.2f}M sq ft | 50 stepped sunlit terraces + rim esplanade |",
        f"| Interior Terraced Civic Bowl | {s['int_terrace_area_sqft']/1e6:,.2f}M sq ft | {sb['int_terrace_area_sqft']/1e6:,.2f}M sq ft | 50 interior terraces vs 12 provisional levels |",
        f"| Central Floor Park (`z=0`) | {s['central_floor_area_m2']*metrics.SQM_TO_SQFT/1e6:,.2f}M sq ft ({s['central_floor_acres']:.1f} ac) | {sb['central_floor_acres']:.1f} ac | Flood-resilient central park & lagoon (`r=150 m`) |",
        f"| Total Open Terrace + Park Space | {s['total_open_terrace_and_park_acres']:,.1f} acres ({s['open_space_to_site_ratio']*100:.0f}% of site) | {sb['total_open_terrace_and_park_acres']:,.1f} acres | Multi-level terraces create >100% effective open space |",
        f"| Residential Gross Floor Area (GFA) | {s['residential_gfa_sqft']/1e6:,.2f}M sq ft ({s['residential_gfa_m2']/1e6:.2f}M m²) | {sb['residential_gfa_sqft']/1e6:,.2f}M sq ft | `22 m` ext. (50 tiers) + `12 m` upper sunlit int. tiers |",
        f"| Residential Net Livable Area (NFA) | {s['residential_nfa_sqft']/1e6:,.2f}M sq ft | {sb['residential_nfa_sqft']/1e6:,.2f}M sq ft | `{int(a['residential_net_to_gross']*100)}%` net-to-gross efficiency |",
        f"| Subsurface Civic / Transit / Commercial GFA | {s['civic_commercial_gfa_sqft']/1e6:,.2f}M sq ft | {sb['civic_commercial_gfa_sqft']/1e6:,.2f}M sq ft | Schools, healthcare, retail, automated transit, MEP |",
        f"| **Total Built Floor Area (GFA)** | **{s['total_built_gfa_sqft']/1e6:,.2f}M sq ft** | {sb['total_built_gfa_sqft']/1e6:,.2f}M sq ft | Site FAR = `{s['floor_area_ratio']:.2f}` |",
        f"| **Housing Capacity (Dwelling Units)** | **{s['dwelling_units']:,} units** | {sb['dwelling_units']:,} units | Avg `{a['avg_unit_net_sqft']:,.0f} sq ft` net 3-BR family home |",
        f"| **Resident Population** | **{s['population']:,} residents** | {sb['population']:,} residents | At `{a['persons_per_unit']:.1f}` persons/unit (Fuller: 70k–125k) |",
        f"| Private Outdoor Terrace / Unit | {s['private_terrace_sqft_per_unit']:,.0f} sq ft / home | {sb['private_terrace_sqft_per_unit']:,.0f} sq ft / home | Sunlit planted balcony overlooking valley |",
        f"| Geodesic Dome Canopy Surface | {s['dome_surface_area_sqft']/1e6:,.2f}M sq ft ({s['dome_steel_metric_tons']:,.0f} t steel) | — | 1/2-mile span, `250 ft` rise spherical cap |",
    ]
    if s["ramp_length_miles"] is not None:
        lines.append(
            f"| Exterior Switchback Ramp (Verified 3D) | {s['ramp_length_miles']:.2f} mi ({s['ramp_length_m']/1000:.2f} km) | — | Max observed climb grade `{s['max_observed_grade']*100:.2f}%` (≤ 8% ADA/road) |"
        )

    hard = c["hard_cost_breakdown_usd"]
    wd = c["with_dome"]
    nd = c["without_dome"]
    ho = c["housing_only"]
    lines.extend([
        "",
        f"## 2. Construction Cost Model ({c['currency']})",
        "",
        "| Cost Component | Baseline ($B) | Share (With Dome) | Basis / Engineering Notes |",
        "|---|---:|---:|---|",
        f"| Foundation & Alluvial Flood Protection | {_fmt_usd_b(hard['foundation_and_flood_protection'])} | {100*hard['foundation_and_flood_protection']/wd['total_baseline_usd']:.1f}% | East St. Louis alluvial deep piles + flood levee (`$420/m²` site) |",
        f"| Megastructure Shell & Slabs | {_fmt_usd_b(hard['megastructure_shell_and_slabs'])} | {100*hard['megastructure_shell_and_slabs']/wd['total_baseline_usd']:.1f}% | Primary concrete/steel terraced skeleton (`$105/sf` GFA) |",
        f"| Modular Residential Fit-Out | {_fmt_usd_b(hard['modular_residential_fitout'])} | {100*hard['modular_residential_fitout']/wd['total_baseline_usd']:.1f}% | Industrialized prefabricated dwellings (`$145/sf` res GFA) |",
        f"| Subsurface Civic, Transit & District MEP | {_fmt_usd_b(hard['civic_transit_and_district_mep'])} | {100*hard['civic_transit_and_district_mep']/wd['total_baseline_usd']:.1f}% | Schools, clinics, transit rings, geothermal/water (`$185/sf`) |",
        f"| Terraces, Planters & Central Park | {_fmt_usd_b(hard['terraces_planters_and_central_park'])} | {100*hard['terraces_planters_and_central_park']/wd['total_baseline_usd']:.1f}% | Waterproofing, green roofs, parkland (`$26/sf`) |",
        f"| Geodesic Sky-Umbrella Dome (Optional) | {_fmt_usd_b(hard['geodesic_sky_umbrella_dome'])} | {100*hard['geodesic_sky_umbrella_dome']/wd['total_baseline_usd']:.1f}% | Long-span space-frame + ETFE glazing (`$165/sf` canopy) |",
        f"| Soft Costs (`16%`) + Megaproject Contingency (`20%`) | {_fmt_usd_b(wd['soft_cost_usd'] + wd['contingency_usd'])} | {100*(wd['soft_cost_usd']+wd['contingency_usd'])/wd['total_baseline_usd']:.1f}% | A&E, financing, Flyvbjerg megaproject risk reserve |",
        f"| **TOTAL — Full Self-Contained City (With Dome)** | **{_fmt_usd_b(wd['total_baseline_usd'])}** | **100.0%** | Range: **{_fmt_usd_b(wd['total_low_usd'])} – {_fmt_usd_b(wd['total_high_usd'])}** (`{_fmt_usd_k(wd['per_dwelling_unit_usd'])}/unit` all-in city) |",
        f"| **TOTAL — Open Crater City (Without Dome)** | **{_fmt_usd_b(nd['total_baseline_usd'])}** | — | Range: **{_fmt_usd_b(nd['total_low_usd'])} – {_fmt_usd_b(nd['total_high_usd'])}** (`{_fmt_usd_k(nd['per_dwelling_unit_usd'])}/unit` all-in city) |",
        f"| **Housing + Terraces Pro-Rata Share (Excl. Civic/Dome)** | **{_fmt_usd_b(ho['total_baseline_usd'])}** | — | **`{_fmt_usd_k(ho['per_dwelling_unit_usd'])}/unit`** (directly comparable to residential + street CapEx) |",
        "",
        f"## 3. Quality-of-Life & Infrastructure vs Distributed Housing Supply (Normalized to {comp['normalized_dwelling_units']:,} Homes / {comp['normalized_population']:,} Residents)",
        "",
        "| Archetype | Land Used (sq mi) | Roads (lane-mi) | All-In Cost / Unit | Muni O&M / Cap / Yr | Private Outdoor (sf) | HVAC (kWh/m²/yr) | Daily VMT / HH | 100-Yr CO₂e (t/cap/yr) | QoL Index |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for row in comp["archetypes"]:
        lbl = row["label"].replace("\n", " ")
        lines.append(
            f"| {lbl} | {row['land_sq_mi']:.2f} | {row['road_lane_miles']:,.0f} | "
            f"{_fmt_usd_k(row['all_in_cost_per_du_usd'])} | ${row['municipal_om_per_capita_yr']:,.0f} | "
            f"{row['private_outdoor_sqft_per_du']:,.0f} | {row['hvac_kwh_per_m2_yr']:.0f} | "
            f"{row['daily_vmt_per_household']:.1f} | {row['lifecycle_co2e_t_per_capita_yr']:.1f} | "
            f"**{row['qol_composite_score']:.1f}** |"
        )

    lines.extend([
        "",
        "### Key Structural Deltas vs Distributed Suburban Sprawl (4 DU/acre)",
        f"- **Land preserved:** **{d['land_saved_acres']:,.0f} acres** (**{d['land_saved_sq_mi']:.2f} sq mi**, a **{d['land_footprint_reduction_pct']:.1f}%** footprint reduction)",
        f"- **Roadway avoided:** **{d['road_lane_miles_avoided']:,.0f} lane-miles** of paved suburban streets avoided",
        f"- **Thermal energy reduction:** **{d['hvac_energy_reduction_pct']:.1f}%** lower heating/cooling demand per m² via shared slabs, earth-bermed core, and optional dome microclimate",
        f"- **Daily driving reduction:** **{d['vmt_reduction_pct']:.1f}%** lower household VMT through 15-minute vertical/ring walkability",
        f"- **Annual municipal O&M savings:** **${d['annual_municipal_om_savings_usd']/1e6:,.1f}M / year** in lower street, pipe, and utility maintenance",
        f"- **Annual lifecycle CO₂e avoided:** **{d['annual_co2e_saved_tonnes']/1e3:,.0f}k metric tons CO₂e / year** (inclusive of 100-year amortized embodied concrete/steel)",
        "",
        "### Honest Engineering Tradeoffs & Risks",
        "- **Capital concentration & phasing:** Unlike suburban tracts built 50 homes at a time, a monolithic 1-mile terraced shell requires multi-billion-dollar upfront foundation and core commitments before the first residents move in (unless constructed in radial pie-slice phases).",
        "- **Alluvial geotechnical risk:** East St. Louis sits on deep Mississippi River alluvial deposits requiring extensive piling, liquefaction mitigation, and levee integration (`$420/m²` site premium included above).",
        "- **High all-in per-unit CapEx:** Including the full civic/transit core and megaproject contingency yields a higher upfront cost per unit than missing-middle townhomes (`$387k`), though lifecycle municipal O&M (`$460/cap/yr` vs `$1,580/cap/yr`) and household auto/energy savings substantially offset the premium over 30–100 years.",
        "- **Embodied carbon & daylighting:** Concrete megastructures incur heavy Year-0 embodied carbon that requires 15–25 years of operational + VMT savings to pay back, and deep interior civic levels rely on light wells / fiber-optic daylighting.",
    ])
    return "\n".join(lines) + "\n"


def main(argv=None):
    args = sys.argv[1:] if argv is None else list(argv)
    out_json = (
        args[0]
        if len(args) >= 1
        else os.path.join(preset_mod.OUTPUT_DIR, "metrics.json")
    )
    out_md = (
        args[1]
        if len(args) >= 2
        else os.path.join(preset_mod.PROJECT_ROOT, "METRICS_REPORT.md")
    )

    report = metrics.compute_full_report()
    os.makedirs(os.path.dirname(os.path.abspath(out_json)), exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)

    md_text = format_markdown_report(report)
    os.makedirs(os.path.dirname(os.path.abspath(out_md)), exist_ok=True)
    with open(out_md, "w", encoding="utf-8") as fh:
        fh.write(md_text)

    s = report["spatial_full_50x50"]
    wd = report["construction_costs"]["with_dome"]
    nd = report["construction_costs"]["without_dome"]
    print(f"wrote: {out_json}")
    print(f"wrote: {out_md}")
    print(f"  Units: {s['dwelling_units']:,} | Pop: {s['population']:,} | Total GFA: {s['total_built_gfa_sqft']/1e6:.2f}M sf")
    print(f"  CapEx (with dome): {_fmt_usd_b(wd['total_baseline_usd'])} ({_fmt_usd_k(wd['per_dwelling_unit_usd'])}/unit)")
    print(f"  CapEx (no dome):   {_fmt_usd_b(nd['total_baseline_usd'])} ({_fmt_usd_k(nd['per_dwelling_unit_usd'])}/unit)")
    return report


if __name__ == "__main__":
    main()
