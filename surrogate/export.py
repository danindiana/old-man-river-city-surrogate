"""OBJ + rhino3dm .3dm export for the surrogate meshes."""

import math
import os
import tempfile


def _sanitize_obj_name(name):
    cleaned = str(name).strip().replace("\n", "_").replace("\r", "_")
    if not cleaned:
        raise ValueError("OBJ object name must not be empty")
    return cleaned


def _ensure_parent_dir(path):
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    return parent


def _atomic_write_text(path, write_fn):
    """Write UTF-8 text via a temporary file in the same directory and replace."""
    parent = _ensure_parent_dir(path)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            write_fn(handle)
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def write_obj(named_meshes, path):
    """named_meshes: dict[str, Mesh]. Single combined OBJ with one
    `o <name>` group per entry."""
    def _write(f):
        f.write("# Old Man River City -- Linux surrogate export\n")
        offset = 0
        for name, mesh in named_meshes.items():
            safe_name = _sanitize_obj_name(name)
            f.write("o %s\n" % safe_name)
            n_verts = len(mesh.vertices)
            for x, y, z in mesh.vertices:
                if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
                    raise ValueError(f"Mesh {safe_name!r} has non-finite vertex")
                f.write("v %.6f %.6f %.6f\n" % (x, y, z))
            for face in mesh.faces:
                if len(face) < 3:
                    raise ValueError(
                        f"Mesh {safe_name!r} has degenerate face with {len(face)} vertices"
                    )
                for idx in face:
                    if idx < 0 or idx >= n_verts:
                        raise ValueError(
                            f"Mesh {safe_name!r} has out-of-range vertex index {idx}"
                        )
                idx_str = " ".join(str(i + offset + 1) for i in face)
                f.write("f %s\n" % idx_str)
            offset += n_verts

    _atomic_write_text(path, _write)


def write_polyline_obj(points, path, name="ramp_path"):
    """Write a 3D polyline as a Wavefront OBJ file."""
    safe_name = _sanitize_obj_name(name)

    def _write(f):
        f.write("o %s\n" % safe_name)
        for x, y, z in points:
            if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
                raise ValueError(f"Polyline {safe_name!r} has non-finite point")
            f.write("v %.6f %.6f %.6f\n" % (x, y, z))
        if len(points) >= 2:
            f.write("l " + " ".join(str(i + 1) for i in range(len(points))) + "\n")

    _atomic_write_text(path, _write)


def write_3dm(named_meshes, path):
    import rhino3dm as r3d

    _ensure_parent_dir(path)
    model = r3d.File3dm()
    for name, mesh in named_meshes.items():
        if len(mesh.vertices) == 0:
            continue
        m = r3d.Mesh()
        for x, y, z in mesh.vertices:
            if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
                raise ValueError(f"Mesh {name!r} has non-finite vertex")
            m.Vertices.Add(x, y, z)
        for face in mesh.faces:
            if len(face) == 3:
                m.Faces.AddFace(face[0], face[1], face[2])
            elif len(face) == 4:
                m.Faces.AddFace(face[0], face[1], face[2], face[3])
            else:
                raise ValueError(
                    f"Rhino .3dm mesh faces must have 3 or 4 vertices (got {len(face)})"
                )
        m.Normals.ComputeNormals()
        m.Compact()

        attrs = r3d.ObjectAttributes()
        attrs.Name = str(name)
        model.Objects.AddMesh(m, attrs)

    ok = model.Write(path, 0)
    if ok is False:
        raise OSError(f"Failed to write 3dm file: {path}")
