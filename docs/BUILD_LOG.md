# Build log

Chronological account of this session's work: the original brief, the
environment claim that turned out wrong, what got built, the real bugs found
along the way, and what's still unproven. Adapted from the working session's
`SESSION.md`.

## Starting point

`source/old_man_river_terraces_v8.py` -- a Rhino/RhinoCommon crater/terrace
mass generator (GhPython component, also runs standalone in Rhino's Python
editor). Per `source/HANDOFF_README.txt`: keep unchanged, do not execute
directly.

`source/fullers_hybrid_option_b.py` -- the runner. Imports v8 as a module (so
v8's guarded `__main__` block never fires) and applies the Fuller
historical-exterior/provisional-interior preset (`FULLER_HYBRID_PRESET`):
site radius 1/2 mile, crater rim 1/4 mile, 500 ft crater depth, 51 vertical
levels at 10 ft (3.048 m) intervals, sourced from Fuller's own critical-path
description of Old Man River's City. This is the file meant to be executed
directly, in Rhino's Python editor.

## Environment claim that turned out wrong

The first pass concluded Rhino tooling was categorically unavailable on this
Linux machine. That was wrong, and corrected mid-session: `rhino3dm` (McNeel's
official cross-platform OpenNURBS geometry kernel) ships manylinux wheels and
installs cleanly with `pip install rhino3dm` — confirmed on this machine,
`rhino3dm-8.32.0-cp310-cp310-manylinux_2_27_x86_64...whl`.

The real limitation is narrower: **`rhino3dm` is the free OpenNURBS kernel,
not RhinoCommon**, and v8 depends on RhinoCommon/Rhino-app-only operations
`rhino3dm` doesn't expose. Confirmed directly against the installed package
(`dir()` on each class, not assumed):

| v8 dependency | present in `rhino3dm` 8.32.0? |
|---|---|
| `Curve.CreateInterpolatedCurve` | No -- absent from `Curve` |
| `Brep.CreateFromLoft` | No |
| `Brep.CreatePlanarBreps` | No |
| `Brep.CreateFromOffsetFace` | No |
| `Intersection.CurveLine` | No -- `Intersection` only has Line/Plane/Sphere primitives (`LineLine`, `LineCircle`, `LinePlane`, ...) |
| `SweepOneRail` | No |
| `scriptcontext.doc` | N/A -- an app-document concept, doesn't exist outside the Rhino application |
| `Mesh` (vertices/faces), `File3dm` (.3dm read/write) | **Yes** -- used directly by this surrogate |

So v8 cannot run unchanged against `rhino3dm`, on Linux or anywhere else
outside the Rhino application/RhinoCommon. See
[`diagrams/02_rhinocommon_vs_rhino3dm`](../diagrams/02_rhinocommon_vs_rhino3dm.svg)
for the full mapping of what v8 needs versus what this repo substitutes.

## What the pure-arithmetic preflight verified

`scripts/run_preflight.py` runs `fullers_hybrid_option_b.preflight_fuller_hybrid()`
standalone (no Rhino, no surrogate mesh code -- just the plain-Python assertions
already in the preset file) against `FULLER_HYBRID_PRESET`. Result: **PASS**,
all six reported values match the numbers already recorded in
`fullers_hybrid_option_b.py`'s own docstring exactly:

| value | m |
|---|---|
| vertical_step | 3.048000 (10 ft) |
| exterior_radial_run | 402.336000 |
| maximum_average_tread | 8.046720 |
| turnaround_margin | 0.946000 |
| central_floor_z | 0.000000 |

This cross-checks the arithmetic the docstring claims was independently
verified, but does not touch v8's own `_validate()` (Rhino-dependent) or
construct any geometry.

## The Linux-native mesh surrogate

`surrogate/` -- a Python package reimplementing v8's non-RhinoCommon-only
logic (radius math, wobble field, level radii — ported verbatim, they never
touched Rhino either) plus mesh-based replacements for every RhinoCommon-only
piece:

- `geometry.py` -- ring point sampling + analytic ray/segment intersection,
  replacing `Intersection.CurveLine`
- `terraces.py` -- quad-strip treads/risers and a triangle-fan floor,
  replacing `Brep.CreateFromLoft` / `Brep.CreatePlanarBreps`
- `ramp.py` -- the switchback + ribbon builder, including a closed-form
  semicircle for the turnaround arc, replacing `rg.Arc(start, tangent, end)`
- `residential.py` -- an inward-displaced shell, replacing
  `Brep.CreateFromOffsetFace`
- `mesh.py` / `export.py` -- an indexed mesh container plus OBJ/.3dm writers

See [`diagrams/01_pipeline_overview`](../diagrams/01_pipeline_overview.svg)
for how these compose end to end, and
[`diagrams/03_module_architecture`](../diagrams/03_module_architecture.svg)
for the module dependency graph.

`python3 scripts/run_surrogate.py` builds the full `FULLER_HYBRID_PRESET`
geometry, runs every containment/grade check v8's algorithm performs, and
writes `output/fuller_hybrid_surrogate.obj`, `output/fuller_hybrid_surrogate.3dm`,
and `output/ramp_path.obj`.

**Result: PASS.** 51 exterior levels, 12 interior levels, max observed climb
grade 0.0795 (limit 0.08 + 0.01 tolerance), 2536 ramp ribbon faces, 14344
total mesh faces. `residential_blocks = 0` in the default preset run, since
the Fuller preset intentionally leaves `residential_depth = 0.0` for its
first (terrace/ramp acceptance) pass.

## Real finding: v8's containment tolerance doesn't survive discretization

First run failed with `climb level 0 out of band`. At 96 ring vertices, the
polygon "boundary" used for `actual_radius_on_ray` has a chord sagitta up to
~0.4 m at 804 m radius versus the true circle, which blew straight through
v8's `1e-6` containment tolerance — a tolerance that assumed an exact NURBS
curve with zero discretization error. This reproduced identically against
both the Fuller preset **and** v8's own engineering-default preset, and even
with `wobble=0`, ruling out a wobble-specific cause: it's a property of
checking a sampled polygon at v8's original tolerance, not a translation bug.

Fix: `geometry.suggested_ring_n(radius)` sizes ring resolution to keep chord
sagitta under 1 mm (adaptive per radius, ~2000 vertices at 804 m), used only
for a separate fine "check ring" set built purely for containment ray-casts
(`terraces.build_check_rings`) — the visible mesh geometry stays at the
original coarse `n=96` since 0.4 m sagitta is visually invisible at this
scale. `geometry.CHECK_TOL` (1 cm, documented in-code) replaces v8's `1e-6`
as the surrogate's realistic pass/fail threshold. With both fixes: clean
pass.

**Open question for a real Rhino run:** whether v8's actual NURBS-curve-based
`Intersection.CurveLine` has the same tight-tolerance fragility for other
reasons (fit tolerance, control-point spacing). This surrogate can't answer
that — only that the *discretized-polygon* version of the same algorithm
needs a realistic tolerance to pass.

## Renders and the dead ends along the way

`output/renders/`: `01_top_plan.png`, `02_oblique.png`, `03_front_elevation.png`
(built via `scripts/render_scene.py`), `04_ramp_closeup.png`,
`06_ramp_flythrough.png` (via `scripts/render_extra.py`), and
`07_radial_section.png` (via `scripts/render_section_diagram.py`, matplotlib —
no Rhino or Blender involved). All under Blender 3.0.1 headless:
`blender --background --python scripts/render_scene.py -- <obj> <out_dir>`.

Every one of these hit a real bug first. See
[`diagrams/04_bugs_found_timeline`](../diagrams/04_bugs_found_timeline.svg)
for the full sequence; summarized:

1. **First render: blank.** Blender's default camera `clip_end` is 100 m; the
   scene spans ~1600 m (`site_radius` 804.672 m). Fixed with explicit
   `clip_start`/`clip_end` on every camera.
2. **Second render: a thin wedge, not a disc.** Ruled out `to_track_quat()`
   instability at straight-down first (switched to explicit
   `rotation_euler`, same broken result) before finding the actual cause:
   `bpy.ops.import_scene.obj` defaults to Y-up; this repo's OBJ is Z-up
   (elevation on Z), so it was silently rotated 90 degrees on import. Fixed
   with explicit `axis_forward="-Y", axis_up="Z"`.
3. **Ramp close-up still showed the whole crater.** `dwell_turn_fraction=0.25`
   means a single landing dwell sweeps 90 degrees of the ~800 m-radius
   circle — nearly as large as the whole site — so a "climb + landing" focus
   window wasn't actually close. Fixed by focusing on climb-only vertices.
4. **"Eye-level" ramp shot showed nothing but one surface, point-blank.**
   This is a zero-thickness shell/loft model, exactly like v8's own Breps —
   no solid mass, no standing clearance (v8's own NOTES section already
   flags this: "not boolean-cut into the tread/riser mass"). A 1.7 m camera
   sits inside the geometry. Replaced with a 15 m chase-cam that actually
   clears it.
5. **Boolean-cut "section" render: no visible cut.** Tried duplicating the
   scene and subtracting a half-space cube in Blender. Boolean modifiers
   need a manifold solid; this model's tread/riser meshes are open shells
   with nothing solid to reveal. Replaced with `07_radial_section.png`, a 2D
   r-vs-z engineering section (matplotlib) — the honest equivalent for a
   shell model, and it shows the ramp path tracking the exterior terrace
   step profile essentially exactly.

## What this surrogate does NOT prove

Confirmed via direct inspection of the installed `rhino3dm` package: it has
no `Curve.CreateInterpolatedCurve`, `Brep.CreateFromLoft`,
`Brep.CreatePlanarBreps`, `Brep.CreateFromOffsetFace`, `SweepOneRail`, or
`Intersection.CurveLine` — those are RhinoCommon/Rhino-app-only, not part of
the free `rhino3dm` kernel. This surrogate's polygon/mesh math is a
diagnostic stand-in, not a proof that v8's actual NURBS-based construction
behaves identically. It answers "is the Fuller-scale geometry, terrace count,
and ramp grade/containment coherent" — not "does v8 run correctly in Rhino."
