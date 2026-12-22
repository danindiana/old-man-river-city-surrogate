# Old Man River's City — Linux-Native Architectural Surrogate, Renders & Urban Economics

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![rhino3dm 8.32](https://img.shields.io/badge/rhino3dm-8.32.0-6db33f.svg)](https://pypi.org/project/rhino3dm/)
[![Blender 3.0+ EEVEE](https://img.shields.io/badge/blender-3.0%2B%20EEVEE-orange.svg)](https://www.blender.org/)
[![Tests: 74 passed](https://img.shields.io/badge/tests-74%20passed-brightgreen.svg)](tests/)

A Linux-native, Rhino-free 3D geometric surrogate, architectural visualization suite, and quantitative urban-economics & quality-of-life model of **R. Buckminster Fuller's *Old Man River's City*** (the 1971 East St. Louis crater megastructure proposal, *Critical Path*, pp. 315–323).

![Old Man River's City — Golden-Hour Aerial Hero View](output/renders/hero_01_golden_hour_aerial.png)

---

## Why This Exists

The original scripts in [`source/`](source/) — `old_man_river_terraces_v8.py` (a crater/terrace mass generator) and `fullers_hybrid_option_b.py` (a preset runner applying Fuller's published dimensions) — are Rhino/RhinoCommon Python meant to run inside Rhino's Python editor.

`rhino3dm`, McNeel's official cross-platform geometry kernel, installs cleanly on Linux (`pip install rhino3dm`), but omits the NURBS loft, offset, and curve-line intersection operations v8 depends on. This repository reimplements those operations as sampled polygons, explicit quad/tri meshes, and analytic ray/segment intersection — preserving v8's exact mathematics while extending it into a **full 50×50 architectural assembly** with a 600-panel geodesic sky-umbrella dome, inhabited apartment facades, hanging terrace greenery, central park lagoon, Mississippi River / Gateway Arch / St. Louis skyline context, and an engineering & urban-economics model.

---

## Architectural Render Gallery

### Blue-Hour Twilight Dusk Illuminated Megacity
![Twilight Dusk Illuminated Aerial](output/renders/hero_05_twilight_dusk_aerial.png)

### Interior Crater Amphitheater & Hanging Gardens under Geodesic Canopy
![Crater Interior Amphitheater](output/renders/hero_02_crater_amphitheater.png)

### Terrace Promenade — Lived-In Gardens, Cedar Pergolas & Z-Fight-Free Switchback Ramp
![Terrace Promenade Closeup](output/renders/hero_03_terrace_promenade.png)

### Open Crater Overview (50×50 Terraces, Stochastic Vegetation, Dome Hidden)
![Open Crater Architectural Overview](output/renders/hero_04_open_crater_overview.png)

| ![Orthographic Top Plan](output/renders/01_top_plan.png) | ![Switchback Ramp Flythrough](output/renders/06_ramp_flythrough.png) |
|---|---|

---

## CAD Architectural Floorplans & Structural Blueprints

### Sheet A-101 — 1-Mile Master Site Plan & Sector Zoning Blueprint
![Master Plan Blueprint](output/renders/11_blueprint_master_plan.png)

### Sheet A-201 — Typical 1:100 Terraced Dwelling Floorplans & Radial Bay Section
![Dwelling Floorplans Blueprint](output/renders/12_blueprint_dwelling_floorplans.png)

### Sheet S-301 — 15° Radial Structural Sector, Subsurface Core & Phased Buildout
![Structural Sector Blueprint](output/renders/13_blueprint_structural_sector.png)

---

## Key Engineering, Cost & Quality-of-Life Metrics

All spatial quantities are integrated directly from the 3D surrogate geometry (`1-mile` / `1,609.3 m` base diameter, `1/2-mile` / `804.7 m` rim opening, `500 ft` / `152.4 m` elevation, `50` exterior + `50` interior `10 ft` terraces, `250 ft` geodesic canopy rise). Full itemized tables, sensitivity ranges, and honest tradeoffs are in [METRICS_REPORT.md](METRICS_REPORT.md) and [`output/metrics.json`](output/metrics.json).

| Dimension | Old Man River's City (50×50 + Dome) | Suburban Sprawl (4 DU/ac) | Mid-Rise / Townhomes (15 DU/ac) | Urban High-Rise (80 DU/ac) |
|---|---:|---:|---:|---:|
| **Housing Capacity (Normalized)** | **29,376 homes** (88,128 pop) | 29,376 homes | 29,376 homes | 29,376 homes |
| **Built Floor Area (GFA)** | **75.52M sq ft** (50.8M res + 24.7M civic) | — | — | — |
| **Urban Land Consumed** | **0.79 sq mi** (503 acres) | 11.47 sq mi (7,344 ac) | 3.06 sq mi (1,958 ac) | 0.57 sq mi (367 ac) |
| **Public Roads Required** | **18 lane-mi** | 455 lane-mi | 153 lane-mi | 41 lane-mi |
| **Private Outdoor / Terrace Space** | **563 sq ft / home** (+ 121 ac interior park) | 6,500 sq ft lawn | 240 sq ft | 55 sq ft balcony |
| **CapEx / Home (Housing Share / Full City)** | **$648k housing** · **$1,053k full city** | $510k | $387k | $572k |
| **Annual Municipal Infra O&M / Capita** | **$460 / yr** (−71% vs sprawl) | $1,580 / yr | $790 / yr | $540 / yr |
| **HVAC Energy Intensity** | **42 kWh/m²/yr** (−70% vs sprawl) | 138 kWh/m²/yr | 86 kWh/m²/yr | 74 kWh/m²/yr |
| **Daily Driving (VMT / Household)** | **11.5 mi / day** (−79% vs sprawl) | 54.0 mi / day | 28.0 mi / day | 14.0 mi / day |
| **100-Yr Lifecycle CO₂e (incl. concrete)** | **3.4 t/cap/yr** (−687k t/yr vs sprawl) | 11.2 t/cap/yr | 6.4 t/cap/yr | 4.6 t/cap/yr |
| **Composite Quality-of-Life Index** | **93 / 100** | 24 / 100 | 66 / 100 | 78 / 100 |

> **2025/2026 USD CapEx:** **$30.94B** full self-contained city with geodesic dome (Low **$24.13B** – High **$42.69B**), **$29.63B** open crater without dome, and **$19.05B (`$648k/unit`)** pro-rata residential + terrace share. Compared to distributed suburban sprawl, the compact megastructure saves **6,841 acres (93.2%)**, **437 lane-miles** of paved streets, **$98.7M/yr** in municipal infrastructure O&M, and **687k metric tons CO₂e/yr**.

---

## Engineering Section & Urban Economics Charts

### True-Scale Radial Section (1:1 Aspect Ratio, Dual Metric/Imperial)
![Radial Section Diagram](output/renders/07_radial_section.png)

### Floor Area, Housing Capacity & Urban Land Footprint
![Spatial and Housing Metrics](output/renders/08_spatial_and_housing_metrics.png)

### Construction Economics & Municipal Lifecycle Cost
![Construction Cost and Economics](output/renders/09_cost_and_economics.png)

### Quality-of-Life & Sustainability vs Distributed Housing Supply
![Quality of Life Comparison](output/renders/10_quality_of_life_comparison.png)

---

## Repository Layout

| Folder / File | Contents |
|---|---|
| [`source/`](source/) | Original Rhino/GhPython scripts (`old_man_river_terraces_v8.py`, `fullers_hybrid_option_b.py`), unmodified |
| [`surrogate/`](surrogate/) | Linux-native geometry, terraces, z-fight-free switchback ramp, residential massing, 50×50 architectural assembly + geodesic dome (`architecture.py`), and urban-economics engine (`metrics.py`) |
| [`rhino_stub/`](rhino_stub/) | Minimal import-only placeholder so `source/*.py` can run preflight checks outside Rhino |
| [`scripts/`](scripts/) | Entry points for preflight, Option B surrogate build, architectural Blender EEVEE gallery, section diagram, metrics report, and comparison charts |
| [`output/`](output/) | Exported `.obj`/`.3dm` geometry (`fuller_hybrid_surrogate.*`, `fuller_architectural_50x50.obj`), `metrics.json`, and all renders/charts in [`output/renders/`](output/renders/) |
| [`tests/`](tests/) | Automated offline `pytest` verification suite (geometry, wobble, terraces, ramp grade, 50×50 dome/architecture, metrics invariants, renderers) |
| [`diagrams/`](diagrams/) | Explanatory Graphviz diagrams (pipeline, RhinoCommon vs `rhino3dm` gap, module graph, bug timeline) |
| [`METRICS_REPORT.md`](METRICS_REPORT.md) | Full spatial, construction-cost, and quality-of-life analysis report |
| [`docs/BUILD_LOG.md`](docs/BUILD_LOG.md) | Detailed engineering log of bugs found and verified root causes |

---

## Pipeline & The RhinoCommon → rhino3dm Gap

![Pipeline overview](diagrams/01_pipeline_overview.svg)

![RhinoCommon vs rhino3dm](diagrams/02_rhinocommon_vs_rhino3dm.svg)

Confirmed with `dir()` against the installed `rhino3dm` 8.32.0 package:

| v8 dependency | present in `rhino3dm`? |
|---|---|
| `Curve.CreateInterpolatedCurve` | No |
| `Brep.CreateFromLoft` | No |
| `Brep.CreatePlanarBreps` | No |
| `Brep.CreateFromOffsetFace` | No |
| `Intersection.CurveLine` | No — only Line/Plane/Sphere primitives |
| `SweepOneRail` | No |
| `scriptcontext.doc` | N/A — an app-document concept |
| `Mesh`, `File3dm` | **Yes** — used directly by this surrogate |

![Bugs found timeline](diagrams/04_bugs_found_timeline.svg)

---

## Quickstart & Reproducibility

```bash
pip install rhino3dm matplotlib pillow numpy

# 1. Pure-arithmetic preflight (no Rhino/rhino3dm required at runtime)
python3 scripts/run_preflight.py

# 2. Build Option B diagnostic surrogate -> output/fuller_hybrid_surrogate.{obj,3dm}
python3 scripts/run_surrogate.py

# 3. Compute spatial, construction-cost & QoL metrics -> output/metrics.json + METRICS_REPORT.md
python3 scripts/analyze_metrics.py

# 4. Generate 1:1 radial section diagram, CAD floorplan blueprints & economics/QoL charts
python3 scripts/render_section_diagram.py
python3 scripts/render_blueprints.py
python3 scripts/render_metrics_charts.py

# 5. Render picturesque 1920x1080 architectural gallery (Blender 3.0+ EEVEE, 5 hero + 2 diagnostic views)
DISPLAY=:0 blender --background --python scripts/render_picturesque.py -- output/renders

# 6. Run full offline lint & test suite
ruff check .
pytest -q
```

## What This Does NOT Prove

This surrogate's polygon/mesh math is a diagnostic and architectural stand-in, not a proof that v8's actual NURBS-based RhinoCommon construction behaves identically inside Rhino. To execute v8 itself, copy `source/old_man_river_terraces_v8.py` and `source/fullers_hybrid_option_b.py` into the same directory on a machine with Rhino 7/8 and run `fullers_hybrid_option_b.py` in Rhino's Python editor.

## Credits & License

Geometry and dimensions: R. Buckminster Fuller, *Old Man River's City* (*Critical Path*, pp. 315–323, via the [R. Buckminster Fuller FAQ](https://www.cjfearnley.com/fuller-faq-5.html)) and the original `source/` scripts. Released under the [MIT License](LICENSE).
