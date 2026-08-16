#!/usr/bin/env python3
"""Run fullers_hybrid_option_b.py's pure-arithmetic preflight check
without Rhino. old_man_river_terraces_v8.py's module-level
`import Rhino.Geometry as rg` only needs to resolve, never get called
for real, for preflight_fuller_hybrid() to run -- rhino_stub/ provides
that import-only placeholder.

The actual RhinoCommon geometry construction (`omr.run(...)`) still
requires Rhino's Python editor, per source/HANDOFF_README.txt. See
scripts/run_surrogate.py for the Linux-native mesh equivalent.
"""
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO_ROOT, "rhino_stub"))
sys.path.insert(0, os.path.join(REPO_ROOT, "source"))

import fullers_hybrid_option_b as fh

result = fh.preflight_fuller_hybrid(fh.FULLER_HYBRID_PRESET)

print("Fuller hybrid preflight: PASS")
for k, v in result.items():
    print(f"  {k:28s} = {v:.6f}")
