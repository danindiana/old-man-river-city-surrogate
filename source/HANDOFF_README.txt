Old Man River City — Option B handoff
======================================

Files
-----
old_man_river_terraces_v8.py
    Rhino/RhinoCommon generator module. Keep unchanged.

fullers_hybrid_option_b.py
    Historical-exterior/provisional-interior preset and the only script
    that should be executed directly for the Fuller hybrid run.

Rhino use
---------
1. Keep both Python files in the same directory.
2. Open and execute fullers_hybrid_option_b.py in Rhino's Python editor.
3. Do not execute old_man_river_terraces_v8.py first; importing it from
   the runner deliberately leaves its guarded engineering-default run off.
4. The runner performs the pure-arithmetic preflight before constructing
   or adding Rhino geometry.

The first run leaves residential_depth at 0.0 to isolate the terrace and
ramp acceptance pass. Interior plan dimensions remain explicitly provisional.
