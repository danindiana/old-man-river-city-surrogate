"""Shared path bootstrap and preset loader for the Fuller hybrid scripts.

Centralizes sys.path setup for `rhino_stub/` and `source/` (or `extracted/`)
so CLI scripts do not duplicate path manipulation or trigger module-import
ordering issues.
"""

import importlib
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RHINO_STUB_DIR = os.path.join(PROJECT_ROOT, "rhino_stub")
SOURCE_DIR = (
    os.path.join(PROJECT_ROOT, "source")
    if os.path.isdir(os.path.join(PROJECT_ROOT, "source"))
    else os.path.join(PROJECT_ROOT, "extracted")
)
EXTRACTED_DIR = SOURCE_DIR
OUTPUT_DIR = (
    os.path.join(PROJECT_ROOT, "output")
    if os.path.isdir(os.path.join(PROJECT_ROOT, "output"))
    else os.path.join(PROJECT_ROOT, "surrogate_out")
)


def ensure_extracted_paths():
    """Idempotently add project root, source/, and rhino_stub/ to sys.path."""
    # Insert in reverse priority so rhino_stub and source resolve cleanly.
    for path in (PROJECT_ROOT, EXTRACTED_DIR, RHINO_STUB_DIR):
        if path not in sys.path:
            sys.path.insert(0, path)


def load_fuller_hybrid():
    """Import and return `fullers_hybrid_option_b.py` using rhino_stub."""
    ensure_extracted_paths()
    return importlib.import_module("fullers_hybrid_option_b")


def get_default_preset():
    """Return a shallow copy of FULLER_HYBRID_PRESET."""
    fh = load_fuller_hybrid()
    return dict(fh.FULLER_HYBRID_PRESET)
