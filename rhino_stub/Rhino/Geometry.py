"""Import-only placeholder for Rhino.Geometry (see Rhino/__init__.py)."""


def __getattr__(name):
    raise AttributeError(
        f"Rhino.Geometry.{name} is unavailable: rhino_stub is an import-only "
        "placeholder for pure-Python preflight outside Rhino/RhinoCommon."
    )
