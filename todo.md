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
