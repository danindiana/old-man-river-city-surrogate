I inspected the repository at commit `7c9c060` and executed it locally. The central result is legitimate, but the repository is not yet cleanly reproducible.

[old-man-river-city-surrogate](https://github.com/danindiana/old-man-river-city-surrogate/tree/master) is a real Linux-native implementation—not merely the earlier Rhino script wrapped around `rhino3dm`.

What it does correctly:

* Reimplements terraces, risers, the floor, ramp, and ribbon as explicit polygon meshes.
* Uses `rhino3dm` only to write the finished mesh into a `.3dm` container.
* Preserves the Fuller-hybrid arithmetic and the exterior-ramp validation logic.
* Includes OBJ/3DM outputs, Blender renders, section diagrams, and a candid limitations section.
* The pure-Python preflight reproduces successfully:

```text
vertical step:          3.048 m / 10 ft
exterior radial run:    402.336 m
maximum average tread:  8.04672 m
turnaround margin:      0.946 m
central floor Z:        0.0 m
```

The important correction is that `rhino3dm` now officially supports Linux through x86-64 and ARM64 manylinux wheels for Python 3.9–3.14. It is not RhinoCommon, however; the package describes itself as OpenNURBS with a RhinoCommon-style API. [Official PyPI package](https://pypi.org/project/rhino3dm/)

## Reproducibility defect

The repository has:

* no `requirements.txt`;
* no `pyproject.toml`;
* no test suite;
* no CI workflow;
* an unpinned `pip install rhino3dm matplotlib` quickstart;
* README badges claiming `rhino3dm==8.32.0`, without actually enforcing that version.

In my clean Python 3.12 environment:

* `scripts/run_preflight.py` passed;
* mesh generation completed far enough to write a 1.34 MB OBJ;
* final execution failed at `.3dm` export with:

```text
ModuleNotFoundError: No module named 'rhino3dm'
```

That failure proves the committed PASS depends on the previously mentioned external venv, rather than a dependency declaration contained in this repository.

The minimum correction should be:

```text
rhino3dm==8.32.0
matplotlib
```

plus:

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python scripts/run_surrogate.py
```

Other cleanup items:

* Two modules refer readers to `SESSION.md`, but that file is absent.
* Validation uses Python `assert` in places; those checks disappear under `python -O` and should become explicit exceptions.
* Generated renders demonstrate visual plausibility, not RhinoCommon/NURBS equivalence.
* The historical basis is largely routed through a secondary Fuller FAQ; primary drawing citations remain necessary.
* Turnaround far-end tangent continuity, subsurface circulation, solid/boolean integration, and the provisional interior dimensions remain unresolved.

So the architectural verdict is good: **Option B has genuinely been implemented.** The engineering verdict is presently: **successful proof of concept, but not yet a self-contained or automatically verified repository.**

Yes. The repository has already proved that the mesh surrogate is viable; the next additions should turn it into a reproducible geometry experiment rather than simply adding more attractive geometry.

## Highest priority: make the current PASS reproducible

Add:

```text
pyproject.toml
requirements-lock.txt
tests/
.github/workflows/test.yml
Makefile
```

I would use:

* `pyproject.toml` for package metadata and direct dependencies;
* a fully pinned lock file for exact regeneration;
* `.venv/` in `.gitignore`;
* CI across Python 3.10–3.14 on Ubuntu;
* an integration test that generates OBJ and 3DM into a temporary directory.

A basic CI acceptance gate should verify:

```text
preflight passes
51 exterior levels
12 provisional interior levels
50 exterior risers
one continuous ramp
max grade <= 0.09
2,536 ribbon faces
14,344 total faces
OBJ parses successfully
3DM reopens successfully
all exported meshes report valid
```

GitHub provides standard Python build/test workflows, while pytest supports parameterizing the same geometry tests over multiple presets. [GitHub Python CI guide](https://docs.github.com/en/actions/tutorials/build-and-test-code/python), [pytest parametrization](https://docs.pytest.org/en/stable/how-to/parametrize.html)

## Replace “PASS” prose with a machine-readable evidence report

Have every run write:

```json
{
  "schema_version": 1,
  "commit": "7c9c060...",
  "preset_sha256": "...",
  "python_version": "3.12.13",
  "rhino3dm_version": "8.32.0",
  "geometry": {
    "exterior_levels": 51,
    "interior_levels": 12,
    "faces": 14344,
    "watertight": false
  },
  "ramp": {
    "continuous": true,
    "maximum_grade": 0.0795,
    "minimum_edge_clearance_m": 1.002,
    "maximum_join_gap_m": 0.0
  },
  "result": "PASS"
}
```

That would embody your usual principle: **models propose; tools test; evidence decides**. README figures could then be generated from the report rather than manually copied into prose.

## Add real mesh QA

The present tests are mostly construction-time geometric checks. Add postconstruction checks on the actual exported objects:

* invalid or degenerate faces;
* zero-area quads;
* inconsistent face winding;
* nonmanifold edges;
* duplicate vertices;
* ribbon self-intersections;
* terrace/ramp triangle intersections;
* bounding-box and unit sanity;
* reopened `.3dm` object count and names.

`rhino3dm.Mesh` exposes validity, closedness and manifold-related inspection facilities, so at least part of this can be checked after serialization rather than trusting the in-memory surrogate. [rhino3dm Mesh API](https://mcneel.github.io/rhino3dm/javascript/api/classes/Mesh.html)

The report should state clearly:

```text
IsValid: true
IsManifold: false
IsClosed: false
```

Here, “not closed” is expected because the landform is a shell; it should be a declared model property rather than an accidental discovery in Blender.

## Property-based and adversarial tests

The existing Fuller preset is one happy-path point. Parameter sweeps should deliberately attack the construction:

* wobble: `0, 0.15, 0.5, 1.0`;
* levels: `2, 12, 24, 51, 101`;
* profiles: all four radial profiles;
* turnaround radius immediately below and above feasibility;
* road width immediately below and above feasibility;
* clockwise/anticlockwise first climb;
* extremely small and very large site scales;
* interior radii approaching zero;
* `python -O`, proving validation does not depend on disabled assertions.

Useful invariants include:

[
r_i-r_{i+1}\ge d_{\text{tread}}
]

[
g_{\max}\le g_{\text{allowed}}+\epsilon
]

[
c_{\min}\ge c_{\text{required}}
]

[
\operatorname{gap}(S_i,S_{i+1})\le\epsilon_{\text{join}}
]

Replace configuration validation `assert`s with explicit `ValueError` or a dedicated `PresetValidationError`.

## Add an optional Rhino.Compute differential backend

This is the most consequential technical extension. Current McNeel documentation says Rhino.Compute can run on Linux servers and expose more than 2,400 RhinoCommon operations, including interpolation, intersections, surface meshing, booleans and mass properties—the exact capability class absent from bare `rhino3dm`. It remains a licensed Rhino service, not a free OpenNURBS replacement. [Rhino.Compute features](https://developer.rhino3d.com/en/guides/compute/features/), [Compute guides](https://developer.rhino3d.com/en/guides/compute/)

An optional backend could produce:

```text
surrogate mesh
        versus
Rhino.Compute NURBS result
```

Then measure:

* Hausdorff distance between corresponding rings;
* maximum elevation/radius deviation;
* ramp length and grade difference;
* area difference;
* containment verdict disagreements;
* curve/mesh topology counts.

That would finally answer the question the current repository properly leaves open: **how closely does the polygon surrogate reproduce the actual RhinoCommon construction?**

## Improve parameter and command-line handling

Replace the hard-coded Python dictionary as the primary interface with a versioned TOML/YAML preset:

```toml
schema_version = 1
name = "fuller-hybrid-v1"
units = "meters"

[exterior]
site_radius = 804.672
rim_radius = 402.336
level_count = 51
height = 152.4

[interior]
floor_radius = 150.0
level_count = 12
depth = 152.4
historical_status = "provisional"
```

Then expose:

```bash
omrc preflight presets/fuller-hybrid.toml
omrc build presets/fuller-hybrid.toml --format obj,3dm
omrc validate output/model.3dm
omrc render output/model.obj
omrc compare output/surrogate.obj output/rhino-reference.obj
```

Critically, put provenance beside every parameter: `primary`, `secondary`, `derived`, or `engineering choice`.

## Add historical-provenance machinery

Create:

```text
sources/
  SOURCES.md
  parameter_provenance.csv
  reference_images/
presets/
  engineering-default.toml
  fuller-hybrid.toml
  historical-exterior-only.toml
```

The provenance table should contain:

| Parameter          |  Value | Status                 | Source                  | Citation/location    |
| ------------------ | -----: | ---------------------- | ----------------------- | -------------------- |
| Site diameter      | 1 mile | sourced                | Fuller text             | page/archival item   |
| Exterior intervals |     50 | derived interpretation | Fuller text             | exact passage        |
| Floor radius       |  150 m | provisional            | none                    | explicitly unsourced |
| Road width         |    4 m | engineering            | feasibility calculation | report equation      |

Stanford’s Fuller papers are the authoritative archival target: the collection includes blueprints, drawings, project files, models and extensive photographic material. [Stanford Fuller papers finding aid](https://oac.cdlib.org/findaid/ark:/13030/tf109n9832)

The repository can also legally include or link the high-resolution 1971 model photograph available under CC BY-SA 4.0, with proper attribution. [Wikimedia Commons reference image](https://commons.wikimedia.org/wiki/File:Old_Man_River%27s_City_initial_design.jpg)

## Geometry additions after hardening

Only after those foundations, I would add:

1. A historically independent umbrella/dome module with span, rise, opening and springline datum—not derived from crater radii.
2. Fifty-level interior mode, kept separate from the current 12-level provisional diagnostic model.
3. Subsurface circulation as a distinct tunnel/road system rather than pretending the exterior switchback represents Fuller’s circulation plan.
4. Solidification mode, giving terraces actual thickness so booleans, cutaways, interior cameras and volume calculations work.
5. Biarc or clothoid turnarounds with verified G1/G2 continuity.
6. Residential module placement based on inhabitable floor plates rather than uniform riser offsets.
7. Solar/shadow, slope, travel-distance and population-capacity analysis.
8. A small interactive parameter viewer—probably Blender or browser/WebGL—showing sourced versus provisional geometry in different colors.

My preferred order is:

```text
reproducibility
→ automated invariants
→ exported-mesh validation
→ evidence report
→ historical provenance
→ Rhino differential testing
→ dome/interior/subsurface architecture
```

That sequence would move the project from a convincing one-off surrogate to a defensible computational reconstruction framework.
