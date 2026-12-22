"""Shared pytest fixtures and path setup for offline surrogate tests."""

import os
import sys

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(PROJECT_ROOT, "scripts")
for _path in (SCRIPTS_DIR, PROJECT_ROOT):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from surrogate import preset as preset_mod  # noqa: E402


@pytest.fixture
def fuller_preset():
    """Return a fresh copy of FULLER_HYBRID_PRESET."""
    return preset_mod.get_default_preset()
