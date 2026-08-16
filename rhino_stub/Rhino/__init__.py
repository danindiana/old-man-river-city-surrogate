# Minimal stub package so `import Rhino.Geometry as rg` succeeds
# outside Rhino, purely to let old_man_river_terraces_v8.py's module
# level import statement resolve for the pure-arithmetic preflight
# check (preflight_fuller_hybrid). No geometry functionality here --
# any actual attribute access from rg.* inside v8's functions will
# raise AttributeError, which is correct: this stub is NOT a Rhino
# replacement, only an import-time placeholder.
