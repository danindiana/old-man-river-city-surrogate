#!/usr/bin/env python3
"""Run fullers_hybrid_option_b.py's pure-arithmetic preflight check
outside Rhino. This machine has no Rhino/rhino3dm, so the geometry
construction in old_man_river_terraces_v8.py cannot run here -- but
its module-level `import Rhino.Geometry as rg` only needs to resolve,
never get called for real, for preflight_fuller_hybrid() to run.
rhino_stub/ provides that import-only placeholder.

Actual geometry construction still requires Rhino's Python editor
per README.txt.
"""
import os
import sys

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from surrogate import preset as preset_mod  # noqa: E402


def run_preflight(preset=None):
    """Run the pure-Python Fuller hybrid preflight check and return its metrics."""
    fh = preset_mod.load_fuller_hybrid()
    target = fh.FULLER_HYBRID_PRESET if preset is None else preset
    return fh.preflight_fuller_hybrid(target)


def main():
    result = run_preflight()
    print("Fuller hybrid preflight: PASS")
    for k, v in result.items():
        print(f"  {k:28s} = {v:.6f}")
    return result


if __name__ == "__main__":
    main()
