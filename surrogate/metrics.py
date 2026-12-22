"""Spatial, structural, construction-cost, and quality-of-life metrics engine
for Buckminster Fuller's Old Man River's City (East St. Louis crater concept).

All physical areas and volumes are computed directly from the 3D geometry
parameters (exact level radii, terrace tread/riser bands, residential depth,
subsurface crater-shell integral, switchback ramp polyline, and spherical-cap
geodesic dome). Economic and urban-comparison benchmarks use transparent,
explicitly parameterized 2025/2026 USD unit rates grounded in US RSMeans,
FHWA, US Census, EIA RECS, and NREL reference ranges, with Low / Baseline /
High sensitivity bands and honest risk/tradeoff accounting.
"""

import math

from . import architecture as arch
from . import geometry as geo
from . import preset as preset_mod
from . import ramp as ramp_mod
from . import terraces

SQM_TO_SQFT = 10.7639104167
SQM_TO_ACRE = 0.000247105381
SQM_TO_SQMI = 3.86102159e-7
M_TO_FT = 3.280839895
M_TO_MI = 0.000621371192
M3_TO_CUFT = 35.3146667215

# Default engineering & economic model assumptions (2025/2026 USD)
DEFAULT_ASSUMPTIONS = {
    # Residential program — calibrated to Fuller's Critical Path (25,000+ families / 70k-125k pop)
    "residential_depth_m": 22.0,          # Stepped exterior dwelling depth (~72 ft incl. rear utility/gallery)
    "interior_residential_depth_m": 12.0, # Upper sunlit interior crater terrace lofts (top 50% of interior tiers)
    "interior_residential_tier_frac": 0.50,
    "residential_net_to_gross": 0.78,     # Net rentable/livable share after shafts/corridors/walls
    "avg_unit_net_sqft": 1350.0,          # Spacious 3-BR family apartment (~125.4 m^2 net)
    "persons_per_unit": 3.0,              # Family-oriented occupancy (Fuller assumed 3.5-5)
    "civic_sqft_per_capita": 280.0,       # Realistic conditioned subsurface civic/schools/retail/clinic/transit GFA
    "civic_floor_height_m": 4.2,          # Average floor-to-floor height in subsurface civic core

    # Geodesic sky-umbrella dome (Fuller tensegrity / space-frame ETFE)
    "dome_rise_m": 76.2,                  # 250 ft cap rise above 500 ft rim
    "dome_steel_kg_per_m2": 32.0,         # Long-span lightweight space-frame steel/aluminum

    # Unit costs — 2025/2026 USD Baseline (Low = 0.78x, High = 1.38x sensitivity)
    "cost_foundation_alluvial_per_m2_site": 420.0,   # Deep piles + flood protection (East St. Louis)
    "cost_shell_structure_per_sqft_gfa": 105.0,      # Primary terraced concrete/steel megastructure
    "cost_residential_fitout_per_sqft_gfa": 145.0,   # Modular/prefab interior finish + MEP
    "cost_civic_transit_per_sqft_gfa": 185.0,        # Subsurface civic, schools, transit, parking
    "cost_terrace_landscape_per_sqft": 26.0,         # Waterproofing, green roof planters, walkways
    "cost_dome_per_sqft_surface": 165.0,             # Long-span geodesic frame + ETFE glazing
    "soft_cost_fraction": 0.16,                      # A&E, permitting, PM, financing
    "contingency_fraction": 0.20,                    # Honest megaproject risk reserve
    "sensitivity_low_mult": 0.78,
    "sensitivity_high_mult": 1.38,
}


def _wobble_mean_r2_factor(wobble):
    """Exact angular average of (1 + w*(A*sin(3t) + B*cos(5t)))^2 over [0, 2pi]."""
    return 1.0 + 0.5 * (wobble ** 2) * (geo.WOBBLE_A ** 2 + geo.WOBBLE_B ** 2)


def _annulus_area(r_outer, r_inner, wobble):
    """Exact area of a wobble-modulated annular band between nominal radii."""
    return math.pi * max(r_outer * r_outer - r_inner * r_inner, 0.0) * _wobble_mean_r2_factor(wobble)


def _ring_perimeter(r, wobble, n=720):
    """Numerical arc length of a wobble-modulated ring at nominal radius r."""
    field = geo.WobbleField(wobble)
    pts = geo.ring_points((0.0, 0.0, 0.0), r, 0.0, field, n)
    total = 0.0
    for i in range(n):
        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        total += math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    return total


def _polyline_length(pts):
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def compute_spatial_metrics(preset=None, assumptions=None, compute_ramp_length=True):
    """Integrate exact areas, floor spaces, housing capacity, and volumes directly
    from the Old Man River's City geometry."""
    if preset is None:
        preset = arch.get_architectural_preset()
    a = dict(DEFAULT_ASSUMPTIONS)
    if assumptions:
        a.update(assumptions)

    wobble = preset["wobble"]
    site_r = preset["site_radius"]
    rim_r = preset["crater_rim_radius"]
    floor_r = preset["central_floor_radius"]
    crater_h = preset["crater_depth"]
    int_depth = preset["interior_depth"]
    ext_tread = preset["terrace_tread_depth"]
    int_tread = preset.get("interior_tread_depth", ext_tread)
    res_depth = a["residential_depth_m"]
    int_res_depth = a["interior_residential_depth_m"]

    ext_radii = geo.compute_level_radii(
        site_r, rim_r, preset["level_count"], ext_tread, preset["radial_profile"]
    )
    int_radii = geo.compute_level_radii(
        rim_r, floor_r, preset["interior_level_count"], int_tread, preset["radial_profile"]
    )

    # 1. Site footprint
    site_area_m2 = math.pi * site_r * site_r * _wobble_mean_r2_factor(wobble)
    central_floor_area_m2 = math.pi * floor_r * floor_r * _wobble_mean_r2_factor(wobble)

    # 2. Exterior terraces (all 51 levels -> 50 intervals + rim esplanade)
    ext_tread_area_m2 = 0.0
    ext_riser_area_m2 = 0.0
    ext_res_gfa_m2 = 0.0
    ext_levels = list(
        terraces.iter_terrace_levels(ext_radii, 0.0, crater_h, ext_tread, shrinking=True)
    )
    ext_step_h = crater_h / (len(ext_levels) - 1)
    for i, _, outer_r, inner_r in ext_levels:
        ext_tread_area_m2 += _annulus_area(outer_r, inner_r, wobble)
        if i < len(ext_levels) - 1:
            perim = _ring_perimeter(inner_r, wobble, n=360)
            ext_riser_area_m2 += perim * ext_step_h
            # Residential band stepped inward behind each exterior riser
            res_inner_r = max(inner_r - res_depth, 0.0)
            ext_res_gfa_m2 += _annulus_area(inner_r, res_inner_r, wobble)

    # 3. Interior terraces (excluding rim esplanade & floor already counted)
    int_tread_area_m2 = 0.0
    int_riser_area_m2 = 0.0
    int_res_gfa_m2 = 0.0
    central_floor_z = crater_h - int_depth
    int_levels = list(
        terraces.iter_terrace_levels(
            int_radii, crater_h, central_floor_z, int_tread, shrinking=True
        )
    )
    int_step_h = abs(int_depth) / (len(int_levels) - 1)
    upper_int_cutoff = max(1, int(round((len(int_levels) - 1) * a["interior_residential_tier_frac"])))
    for i, _, outer_r, inner_r in int_levels:
        if 0 < i < len(int_levels) - 1:
            int_tread_area_m2 += _annulus_area(outer_r, inner_r, wobble)
        if i < len(int_levels) - 1:
            perim = _ring_perimeter(inner_r, wobble, n=360)
            int_riser_area_m2 += perim * int_step_h
            # Upper sunlit interior crater tiers also house terraced residences
            if i < upper_int_cutoff:
                int_res_gfa_m2 += _annulus_area(outer_r + int_res_depth, outer_r, wobble)

    # 4. Hollow crater-shell volume beneath the exterior & interior slopes
    #    Integrate pi * (r_ext(z)^2 - r_int(z)^2) * dz via 200 vertical slices.
    n_slices = 200
    dz = crater_h / n_slices
    shell_vol_m3 = 0.0
    w2 = _wobble_mean_r2_factor(wobble)
    for k in range(n_slices):
        u = (k + 0.5) / n_slices  # 0 at z=0, 1 at z=rim
        # Map u to exterior & interior nominal radii (linear interp across level_radii)
        ext_f = u * (len(ext_radii) - 1)
        ei = min(int(ext_f), len(ext_radii) - 2)
        ef = ext_f - ei
        r_ext = ext_radii[ei] + ef * (ext_radii[ei + 1] - ext_radii[ei])

        # Interior radii run from rim (idx 0, z=crater_h) down to floor (idx -1, z=0)
        int_u = 1.0 - u
        int_f = int_u * (len(int_radii) - 1)
        ii = min(int(int_f), len(int_radii) - 2)
        ifrac = int_f - ii
        r_int = int_radii[ii] + ifrac * (int_radii[ii + 1] - int_radii[ii])

        shell_vol_m3 += math.pi * max(r_ext * r_ext - r_int * r_int, 0.0) * w2 * dz

    # 5. Residential housing capacity (exterior 50 tiers + upper sunlit interior tiers)
    total_res_gfa_m2 = ext_res_gfa_m2 + int_res_gfa_m2
    ext_res_gfa_sqft = total_res_gfa_m2 * SQM_TO_SQFT
    ext_res_nfa_sqft = ext_res_gfa_sqft * a["residential_net_to_gross"]
    dwelling_units = int(round(ext_res_nfa_sqft / a["avg_unit_net_sqft"]))
    population = int(round(dwelling_units * a["persons_per_unit"]))
    open_terrace_total_m2 = ext_tread_area_m2 + int_tread_area_m2 + central_floor_area_m2
    private_terrace_sqft_per_unit = (ext_tread_area_m2 * SQM_TO_SQFT) / max(dwelling_units, 1)

    # Programmed subsurface civic/commercial/schools/transit GFA (bounded by hollow core capacity)
    res_vol_m3 = ext_res_gfa_m2 * ext_step_h + int_res_gfa_m2 * int_step_h
    remaining_core_vol_m3 = max(shell_vol_m3 - res_vol_m3, 0.0)
    max_civic_gfa_m2 = remaining_core_vol_m3 * 0.35 / a["civic_floor_height_m"]
    civic_gfa_m2 = min((population * a["civic_sqft_per_capita"]) / SQM_TO_SQFT, max_civic_gfa_m2)
    civic_core_vol_utilization = (civic_gfa_m2 * a["civic_floor_height_m"]) / max(remaining_core_vol_m3, 1.0)

    # 6. Geodesic dome sky-umbrella (spherical cap over rim_r)
    dome_rise = preset.get("dome_rise_m", a["dome_rise_m"])
    dome_sphere_r = (rim_r * rim_r + dome_rise * dome_rise) / (2.0 * dome_rise)
    dome_area_m2 = 2.0 * math.pi * dome_sphere_r * dome_rise
    dome_cap_vol_m3 = (
        (math.pi * dome_rise / 6.0) * (3.0 * rim_r * rim_r + dome_rise * dome_rise)
    )
    # Interior bowl open air volume below the rim
    bowl_air_vol_m3 = 0.0
    for k in range(n_slices):
        int_u = 1.0 - (k + 0.5) / n_slices
        int_f = int_u * (len(int_radii) - 1)
        ii = min(int(int_f), len(int_radii) - 2)
        r_int = int_radii[ii] + (int_f - ii) * (int_radii[ii + 1] - int_radii[ii])
        bowl_air_vol_m3 += math.pi * r_int * r_int * w2 * dz
    dome_steel_tonnes = (dome_area_m2 * a["dome_steel_kg_per_m2"]) / 1000.0

    # 7. Switchback ramp exact 3D polyline length
    ramp_length_m = None
    max_observed_grade = None
    if compute_ramp_length:
        field = geo.WobbleField(wobble)
        check_rings = terraces.build_check_rings(
            (0.0, 0.0, 0.0), ext_radii, 0.0, crater_h, ext_tread, field
        )
        path_pts, max_observed_grade, _ = ramp_mod.build_switchback_and_ribbon(
            (0.0, 0.0, 0.0),
            check_rings,
            preset["max_ramp_grade"],
            preset["grade_tolerance"],
            preset["road_width"],
            preset["edge_clearance"],
            preset["turnaround_radius"],
            preset["dwell_turn_fraction"],
            field,
        )
        ramp_length_m = _polyline_length(path_pts)

    total_built_gfa_m2 = total_res_gfa_m2 + civic_gfa_m2
    site_acres = site_area_m2 * SQM_TO_ACRE

    return {
        "site_footprint_m2": site_area_m2,
        "site_footprint_sqft": site_area_m2 * SQM_TO_SQFT,
        "site_footprint_acres": site_acres,
        "site_footprint_sq_mi": site_area_m2 * SQM_TO_SQMI,
        "base_diameter_m": 2.0 * site_r,
        "rim_diameter_m": 2.0 * rim_r,
        "rim_elevation_m": crater_h,
        "ext_levels": len(ext_levels),
        "int_levels": len(int_levels),
        "ext_terrace_area_m2": ext_tread_area_m2,
        "ext_terrace_area_sqft": ext_tread_area_m2 * SQM_TO_SQFT,
        "ext_terrace_acres": ext_tread_area_m2 * SQM_TO_ACRE,
        "int_terrace_area_m2": int_tread_area_m2,
        "int_terrace_area_sqft": int_tread_area_m2 * SQM_TO_SQFT,
        "central_floor_area_m2": central_floor_area_m2,
        "central_floor_acres": central_floor_area_m2 * SQM_TO_ACRE,
        "total_open_terrace_and_park_m2": open_terrace_total_m2,
        "total_open_terrace_and_park_acres": open_terrace_total_m2 * SQM_TO_ACRE,
        "open_space_to_site_ratio": open_terrace_total_m2 / site_area_m2,
        "residential_depth_m": res_depth,
        "residential_gfa_m2": total_res_gfa_m2,
        "residential_gfa_sqft": ext_res_gfa_sqft,
        "residential_nfa_sqft": ext_res_nfa_sqft,
        "civic_commercial_gfa_m2": civic_gfa_m2,
        "civic_commercial_gfa_sqft": civic_gfa_m2 * SQM_TO_SQFT,
        "civic_core_vol_utilization": civic_core_vol_utilization,
        "total_built_gfa_m2": total_built_gfa_m2,
        "total_built_gfa_sqft": total_built_gfa_m2 * SQM_TO_SQFT,
        "floor_area_ratio": total_built_gfa_m2 / site_area_m2,
        "shell_volume_m3": shell_vol_m3,
        "dwelling_units": dwelling_units,
        "avg_unit_net_sqft": a["avg_unit_net_sqft"],
        "population": population,
        "gross_density_du_per_acre": dwelling_units / site_acres,
        "gross_density_pop_per_sq_mi": population / (site_area_m2 * SQM_TO_SQMI),
        "private_terrace_sqft_per_unit": private_terrace_sqft_per_unit,
        "dome_surface_area_m2": dome_area_m2,
        "dome_surface_area_sqft": dome_area_m2 * SQM_TO_SQFT,
        "dome_steel_metric_tons": dome_steel_tonnes,
        "enclosed_crater_volume_m3": bowl_air_vol_m3 + dome_cap_vol_m3,
        "ramp_length_m": ramp_length_m,
        "ramp_length_miles": ramp_length_m * M_TO_MI if ramp_length_m is not None else None,
        "max_observed_grade": max_observed_grade,
    }


def compute_construction_costs(spatial, assumptions=None):
    """Compute itemized 2025/2026 USD capital cost breakdown (Low / Baseline / High),
    both with and without the optional geodesic sky-umbrella dome."""
    a = dict(DEFAULT_ASSUMPTIONS)
    if assumptions:
        a.update(assumptions)

    res_gfa_sf = spatial["residential_gfa_sqft"]
    civic_gfa_sf = spatial["civic_commercial_gfa_sqft"]
    total_gfa_sf = spatial["total_built_gfa_sqft"]
    landscape_sf = spatial["total_open_terrace_and_park_m2"] * SQM_TO_SQFT
    dome_sf = spatial["dome_surface_area_sqft"]

    hard_items = {
        "foundation_and_flood_protection": (
            spatial["site_footprint_m2"] * a["cost_foundation_alluvial_per_m2_site"]
        ),
        "megastructure_shell_and_slabs": (
            total_gfa_sf * a["cost_shell_structure_per_sqft_gfa"]
        ),
        "modular_residential_fitout": (
            res_gfa_sf * a["cost_residential_fitout_per_sqft_gfa"]
        ),
        "civic_transit_and_district_mep": (
            civic_gfa_sf * a["cost_civic_transit_per_sqft_gfa"]
        ),
        "terraces_planters_and_central_park": (
            landscape_sf * a["cost_terrace_landscape_per_sqft"]
        ),
        "geodesic_sky_umbrella_dome": (
            dome_sf * a["cost_dome_per_sqft_surface"]
        ),
    }

    hard_with_dome = sum(hard_items.values())
    hard_no_dome = hard_with_dome - hard_items["geodesic_sky_umbrella_dome"]
    # Housing-only pro-rata share (excludes commercial/schools/hospital/dome; directly
    # comparable to residential + municipal infrastructure CapEx in distributed supply)
    res_share = res_gfa_sf / max(total_gfa_sf, 1.0)
    hard_housing_only = (
        hard_items["foundation_and_flood_protection"] * res_share
        + hard_items["megastructure_shell_and_slabs"] * res_share
        + hard_items["modular_residential_fitout"]
        + hard_items["terraces_planters_and_central_park"] * 0.70
    )

    def _finish(hard_total):
        soft = hard_total * a["soft_cost_fraction"]
        contingency = (hard_total + soft) * a["contingency_fraction"]
        base = hard_total + soft + contingency
        return {
            "hard_cost_usd": hard_total,
            "soft_cost_usd": soft,
            "contingency_usd": contingency,
            "total_baseline_usd": base,
            "total_low_usd": base * a["sensitivity_low_mult"],
            "total_high_usd": base * a["sensitivity_high_mult"],
            "per_dwelling_unit_usd": base / max(spatial["dwelling_units"], 1),
            "per_capita_usd": base / max(spatial["population"], 1),
            "per_total_gfa_sqft_usd": base / max(total_gfa_sf, 1.0),
        }

    return {
        "currency": "2025/2026 USD",
        "hard_cost_breakdown_usd": hard_items,
        "with_dome": _finish(hard_with_dome),
        "without_dome": _finish(hard_no_dome),
        "housing_only": _finish(hard_housing_only),
    }


def compute_housing_comparison(spatial, costs):
    """Compare Old Man River's City against 3 existing US distributed housing
    supply archetypes normalized to the EXACT same number of dwelling units
    and resident population."""
    du = spatial["dwelling_units"]
    pop = spatial["population"]

    # Estimate all-in cost per dwelling unit (private housing + allocated public
    # municipal infrastructure: roads, water/sewer mains, electric, stormwater, schools/parks)
    omr_per_du_with_dome = costs["with_dome"]["per_dwelling_unit_usd"]
    omr_per_du_no_dome = costs["without_dome"]["per_dwelling_unit_usd"]
    omr_acres = spatial["site_footprint_acres"]

    # Reference benchmarks (US Census / RSMeans / Urban3 / FHWA / EIA RECS / NREL):
    # - Suburban sprawl (4 DU/acre): ~1,800 sf home ($395k) + ~$115k allocated roads/pipes/grid
    # - Missing-middle townhomes (15 DU/acre): ~1,500 sf unit ($335k) + ~$52k public infra
    # - Conventional high-rise towers (80 DU/acre): ~1,200 sf unit ($540k) + ~$32k public infra
    archetypes = [
        {
            "id": "omr_crater_full",
            "label": "Old Man River's City\n(50×50 Crater + Dome)",
            "short_label": "Old Man River\n(With Dome)",
            "density_du_per_acre": spatial["gross_density_du_per_acre"],
            "land_acres": omr_acres,
            "land_sq_mi": omr_acres / 640.0,
            "road_lane_miles": 18.0,            # Internal ring arteries + radial connectors
            "utility_pipe_ft_per_du": 14.0,     # Stacked risers & ring trunks
            "all_in_cost_per_du_usd": omr_per_du_with_dome,
            "all_in_cost_per_du_no_dome_usd": omr_per_du_no_dome,
            "municipal_om_per_capita_yr": 460.0,
            "private_outdoor_sqft_per_du": spatial["private_terrace_sqft_per_unit"],
            "shared_park_acres": spatial["central_floor_acres"] + spatial["int_terrace_area_m2"] * SQM_TO_ACRE,
            "hvac_kwh_per_m2_yr": 42.0,         # Shared slabs + earth-bermed core + dome buffer
            "daily_vmt_per_household": 11.5,    # Internal walk/funicular/trolley + regional rail
            "walk_to_amenities_min": 6.0,
            # Operational + transport + 100-yr amortized concrete/steel embodied carbon
            "lifecycle_co2e_t_per_capita_yr": 3.4,
            "walkability_score": 96,
        },
        {
            "id": "suburban_sprawl",
            "label": "Distributed Suburban\nSprawl (4 DU/acre)",
            "short_label": "Suburban Sprawl\n(4 DU/ac)",
            "density_du_per_acre": 4.0,
            "land_acres": du / 4.0,
            "land_sq_mi": (du / 4.0) / 640.0,
            "road_lane_miles": du * 0.0155,     # ~82 linear ft of lane per suburban lot
            "utility_pipe_ft_per_du": 115.0,    # Distributed water + sewer + storm mains
            "all_in_cost_per_du_usd": 510_000.0,
            "municipal_om_per_capita_yr": 1_580.0,
            "private_outdoor_sqft_per_du": 6_500.0,  # Private lawn (high water/mow cost)
            "shared_park_acres": 140.0,
            "hvac_kwh_per_m2_yr": 138.0,        # 6-sided exposed detached envelope (Midwest climate)
            "daily_vmt_per_household": 54.0,    # Auto-dependent exurban commuting
            "walk_to_amenities_min": 38.0,
            "lifecycle_co2e_t_per_capita_yr": 11.2,
            "walkability_score": 22,
        },
        {
            "id": "missing_middle",
            "label": "Distributed Mid-Rise /\nTownhomes (15 DU/acre)",
            "short_label": "Mid-Rise / Townhome\n(15 DU/ac)",
            "density_du_per_acre": 15.0,
            "land_acres": du / 15.0,
            "land_sq_mi": (du / 15.0) / 640.0,
            "road_lane_miles": du * 0.0052,
            "utility_pipe_ft_per_du": 42.0,
            "all_in_cost_per_du_usd": 387_000.0,
            "municipal_om_per_capita_yr": 790.0,
            "private_outdoor_sqft_per_du": 240.0,
            "shared_park_acres": 210.0,
            "hvac_kwh_per_m2_yr": 86.0,
            "daily_vmt_per_household": 28.0,
            "walk_to_amenities_min": 14.0,
            "lifecycle_co2e_t_per_capita_yr": 6.4,
            "walkability_score": 71,
        },
        {
            "id": "urban_highrise",
            "label": "Conventional Urban\nHigh-Rise (80 DU/acre)",
            "short_label": "Urban High-Rise\n(80 DU/ac)",
            "density_du_per_acre": 80.0,
            "land_acres": du / 80.0,
            "land_sq_mi": (du / 80.0) / 640.0,
            "road_lane_miles": du * 0.0014,
            "utility_pipe_ft_per_du": 18.0,
            "all_in_cost_per_du_usd": 572_000.0,
            "municipal_om_per_capita_yr": 540.0,
            "private_outdoor_sqft_per_du": 55.0,  # Small Juliette / high-rise balcony
            "shared_park_acres": 95.0,
            "hvac_kwh_per_m2_yr": 74.0,         # Glass curtain-wall solar gain/heat loss
            "daily_vmt_per_household": 14.0,
            "walk_to_amenities_min": 7.0,
            "lifecycle_co2e_t_per_capita_yr": 4.6,
            "walkability_score": 92,
        },
    ]

    # Compute transparent composite Quality-of-Life & Sustainability Index (0-100)
    # Weights: Land Preservation (15%), Thermal Efficiency (15%), Mobility/Low VMT (20%),
    # Walkability/15-min Access (20%), Outdoor Green Access (15%), Municipal Fiscal Health (15%)
    for row in archetypes:
        land_score = max(0.0, min(100.0, 100.0 * (1.0 - (row["land_acres"] - 300.0) / 8000.0)))
        thermal_score = max(0.0, min(100.0, 100.0 * (1.0 - (row["hvac_kwh_per_m2_yr"] - 35.0) / 115.0)))
        vmt_score = max(0.0, min(100.0, 100.0 * (1.0 - (row["daily_vmt_per_household"] - 10.0) / 50.0)))
        walk_score = float(row["walkability_score"])
        # Diminishing returns on private outdoor space above 800 sqft + shared park bonus
        outdoor_score = min(100.0, 65.0 * min(1.0, row["private_outdoor_sqft_per_du"] / 650.0)
                            + 35.0 * min(1.0, row["shared_park_acres"] / 250.0))
        fiscal_score = max(0.0, min(100.0, 100.0 * (1.0 - (row["municipal_om_per_capita_yr"] - 400.0) / 1300.0)))
        row["subscores"] = {
            "land_preservation": round(land_score, 1),
            "thermal_efficiency": round(thermal_score, 1),
            "low_vmt_mobility": round(vmt_score, 1),
            "walkability_access": round(walk_score, 1),
            "outdoor_green_space": round(outdoor_score, 1),
            "municipal_fiscal_health": round(fiscal_score, 1),
        }
        row["qol_composite_score"] = round(
            0.15 * land_score
            + 0.15 * thermal_score
            + 0.20 * vmt_score
            + 0.20 * walk_score
            + 0.15 * outdoor_score
            + 0.15 * fiscal_score,
            1,
        )

    sprawl = archetypes[1]
    return {
        "normalized_dwelling_units": du,
        "normalized_population": pop,
        "archetypes": archetypes,
        "deltas_vs_suburban_sprawl": {
            "land_saved_acres": sprawl["land_acres"] - omr_acres,
            "land_saved_sq_mi": (sprawl["land_acres"] - omr_acres) / 640.0,
            "land_footprint_reduction_pct": 100.0 * (1.0 - omr_acres / sprawl["land_acres"]),
            "road_lane_miles_avoided": sprawl["road_lane_miles"] - archetypes[0]["road_lane_miles"],
            "hvac_energy_reduction_pct": 100.0 * (1.0 - archetypes[0]["hvac_kwh_per_m2_yr"] / sprawl["hvac_kwh_per_m2_yr"]),
            "vmt_reduction_pct": 100.0 * (1.0 - archetypes[0]["daily_vmt_per_household"] / sprawl["daily_vmt_per_household"]),
            "annual_municipal_om_savings_usd": (sprawl["municipal_om_per_capita_yr"] - archetypes[0]["municipal_om_per_capita_yr"]) * pop,
            "annual_co2e_saved_tonnes": (sprawl["lifecycle_co2e_t_per_capita_yr"] - archetypes[0]["lifecycle_co2e_t_per_capita_yr"]) * pop,
        },
    }


def compute_full_report(preset=None, assumptions=None, compute_ramp_length=True):
    """Build the complete JSON-serializable engineering, economic, and QoL report,
    comparing both Option B (12 interior levels) and Full Fuller (50 interior levels)."""
    full_preset = arch.get_architectural_preset() if preset is None else preset
    option_b_preset = dict(preset_mod.get_default_preset())

    spatial_full = compute_spatial_metrics(
        full_preset, assumptions=assumptions, compute_ramp_length=compute_ramp_length
    )
    spatial_option_b = compute_spatial_metrics(
        option_b_preset, assumptions=assumptions, compute_ramp_length=False
    )
    costs = compute_construction_costs(spatial_full, assumptions=assumptions)
    comparison = compute_housing_comparison(spatial_full, costs)

    return {
        "model": "Old Man River's City — R. Buckminster Fuller (East St. Louis Megastructure)",
        "assumptions": dict(DEFAULT_ASSUMPTIONS, **(assumptions or {})),
        "spatial_full_50x50": spatial_full,
        "spatial_option_b_50x12": spatial_option_b,
        "construction_costs": costs,
        "housing_comparison": comparison,
    }
