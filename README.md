# Old Man River City -- Linux-native surrogate

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![rhino3dm 8.32](https://img.shields.io/badge/rhino3dm-8.32.0-6db33f.svg)](https://pypi.org/project/rhino3dm/)
[![Blender 3.0 headless](https://img.shields.io/badge/blender-3.0.1%20headless-orange.svg)](https://www.blender.org/)
[![status: proof-of-concept](https://img.shields.io/badge/status-proof--of--concept-yellow.svg)](docs/BUILD_LOG.md)

A Linux-native, Rhino-free build of R. Buckminster Fuller's **Old Man River's
City** (the 1971 East St. Louis crater-city proposal): a mesh-based surrogate
for a RhinoCommon terrace/ramp generator script, verified against Fuller's
own published dimensions, rendered headless with Blender.

![Plan view of the Fuller-scale crater with switchback ramp](output/renders/01_top_plan.png)

## Why this exists

The source scripts in [`source/`](source/) — `old_man_river_terraces_v8.py`
(a crater/terrace mass generator) and `fullers_hybrid_option_b.py` (a preset
runner applying Fuller's own published dimensions) — are Rhino/RhinoCommon
Python, meant to run inside Rhino's Python editor. This machine has no Rhino.

`rhino3dm`, McNeel's official cross-platform geometry kernel, **does**
install cleanly on Linux (`pip install rhino3dm`) — but it's the free
OpenNURBS kernel, not RhinoCommon, and is missing the specific loft/offset/
intersection operations v8 depends on (confirmed by inspecting the installed
package directly, not assumed — see the table below). So this repo
reimplements those specific operations as sampled polygons, explicit quad
meshes, and analytic ray/segment intersection — preserving v8's actual
mathematics (radius weighting, the fixed-phase wobble field, the switchback
ramp's climb/landing/turnaround construction, every containment and grade
check) without needing Rhino at all.

## What's here

| Folder | Contents |
|---|---|
| [`source/`](source/) | The original Rhino scripts, unmodified |
| [`surrogate/`](surrogate/) | The Linux-native mesh package (geometry math, terraces, ramp, residential massing, export) |
| [`rhino_stub/`](rhino_stub/) | A minimal import-only placeholder so `source/*.py` can be imported outside Rhino |
| [`scripts/`](scripts/) | Entry points: build, preflight-only, and three render scripts |
| [`output/`](output/) | Generated `.obj`/`.3dm` geometry and every render |
| [`diagrams/`](diagrams/) | Explanatory Graphviz diagrams (pipeline, capability gap, module graph, bug timeline) |
| [`docs/BUILD_LOG.md`](docs/BUILD_LOG.md) | Full narrative: what was built, the real bugs hit, what's still unproven |

## What we built

![Pipeline overview](diagrams/01_pipeline_overview.svg)

`scripts/run_surrogate.py` runs the pure-arithmetic preflight, then builds
the full `FULLER_HYBRID_PRESET` geometry — exterior and interior terrace
domains, the central floor, the switchback ramp with every containment/grade
check v8's algorithm performs, and (when enabled) residential massing — and
exports it to OBJ and `.3dm`.

**Result: PASS.** 51 exterior levels, 12 interior levels, max observed climb
grade 0.0795 (limit 0.08 + 0.01 tolerance), 2536 ramp ribbon faces, 14344
total mesh faces.

| ![Oblique view](output/renders/02_oblique.png) | ![Ramp flythrough](output/renders/06_ramp_flythrough.png) |
|---|---|

![Radial section: ramp path tracking the terrace step profile](output/renders/07_radial_section.png)

The 2D section above is the clearest single proof this produces: the red
switchback ramp path tracks the exterior terrace step profile essentially
exactly, all the way from the rim esplanade down to site datum.

## The RhinoCommon → rhino3dm gap

![RhinoCommon vs rhino3dm](diagrams/02_rhinocommon_vs_rhino3dm.svg)

Confirmed with `dir()` against the installed `rhino3dm` 8.32.0 package, not
assumed:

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

## Problems along the way

![Bugs found timeline](diagrams/04_bugs_found_timeline.svg)

Five real problems were hit and fixed while building this, not just typos:
a wrong initial claim about Rhino tooling on Linux, a containment check that
failed at Fuller's actual scale (traced to polygon chord sagitta, not
wobble, not a translation bug — reproduced identically against v8's own
default preset and with wobble disabled), two Blender rendering bugs (camera
clip distance, an OBJ importer axis default silently rotating the model 90
degrees), and a boolean "cutaway" render that silently did nothing because
this model has no solid interior to cut into. Full account with root causes
in [`docs/BUILD_LOG.md`](docs/BUILD_LOG.md).

## Quickstart

```bash
pip install rhino3dm matplotlib

# Pure-arithmetic preflight, no Rhino/rhino3dm needed at runtime
python3 scripts/run_preflight.py

# Full surrogate build -- writes output/*.obj, *.3dm
python3 scripts/run_surrogate.py

# Renders (needs Blender; apt install blender or https://www.blender.org/)
blender --background --python scripts/render_scene.py -- output/fuller_hybrid_surrogate.obj output/renders
blender --background --python scripts/render_extra.py -- output/fuller_hybrid_surrogate.obj output/renders

# 2D radial section (matplotlib only, no Blender)
python3 scripts/render_section_diagram.py
```

## What this does NOT prove

This surrogate's polygon/mesh math is a diagnostic stand-in, not a proof
that v8's actual NURBS-based RhinoCommon construction behaves identically.
It answers "is the Fuller-scale geometry, terrace count, and ramp
grade/containment coherent" — not "does v8 run correctly in Rhino." To
actually run v8 itself: copy `source/old_man_river_terraces_v8.py` and
`source/fullers_hybrid_option_b.py` into the same directory on a machine
with Rhino 7/8, and execute `fullers_hybrid_option_b.py` (not v8 directly)
in Rhino's Python editor.

## Credits

Geometry and preset design: the original `source/` scripts and Fuller's
published dimensions (R. Buckminster Fuller, *Old Man River's City*, critical
path description pp. 315–323, via the
[R. Buckminster Fuller FAQ](https://www.cjfearnley.com/fuller-faq-5.html)).
Surrogate implementation, bug-hunting, and this repo: built with
[Claude Code](https://claude.com/claude-code).

## License

[MIT](LICENSE)
