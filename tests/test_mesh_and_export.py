"""Unit tests for surrogate.mesh and surrogate.export."""

import sys
import types

import pytest

from surrogate import export
from surrogate.mesh import Mesh, fan_disc, ribbon_strip, ring_strip


def test_mesh_basic_and_self_extend():
    m = Mesh()
    a = m.add_vertex(0, 0, 0)
    b = m.add_vertex(1, 0, 0)
    c = m.add_vertex(1, 1, 0)
    d = m.add_vertex(0, 1, 0)
    m.add_quad(a, b, c, d)
    m.add_tri(a, b, c)
    assert len(m) == 2

    # Self-extension must not loop infinitely and must offset face indices cleanly.
    m.extend(m)
    assert len(m.vertices) == 8
    assert len(m.faces) == 4
    assert m.faces[2] == (4, 5, 6, 7)
    assert m.faces[3] == (4, 5, 6)


def test_mesh_rejects_bad_coords_and_indices():
    m = Mesh()
    with pytest.raises(ValueError, match="Non-finite"):
        m.add_vertex(float("nan"), 0.0, 0.0)
    with pytest.raises(ValueError, match="Non-finite"):
        m.add_vertex(0.0, float("inf"), 0.0)

    m.add_vertex(0, 0, 0)
    m.add_vertex(1, 0, 0)
    m.add_vertex(0, 1, 0)
    with pytest.raises(ValueError, match="out of range"):
        m.add_tri(0, 1, 5)
    with pytest.raises(ValueError, match="out of range"):
        m.add_tri(-1, 0, 1)
    with pytest.raises(ValueError, match="out of range"):
        m.add_tri(True, 0, 1)


def test_mesh_builders_and_validation():
    outer = [(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0)]
    inner = [(0.5, 0, 0), (0, 0.5, 0), (-0.5, 0, 0), (0, -0.5, 0)]
    strip = ring_strip(outer, inner)
    assert len(strip.vertices) == 8
    assert len(strip.faces) == 4

    disc = fan_disc((0, 0, 0), outer)
    assert len(disc.vertices) == 5
    assert len(disc.faces) == 4

    ribbon = ribbon_strip([(0, 0, 0), (1, 0, 0), (2, 0, 0)],
                          [(0, 1, 0), (1, 1, 0), (2, 1, 0)])
    assert len(ribbon.vertices) == 6
    assert len(ribbon.faces) == 2

    with pytest.raises(ValueError, match="equal ring lengths"):
        ring_strip(outer, inner[:3])
    with pytest.raises(ValueError, match="at least 3"):
        ring_strip(outer[:2], inner[:2])
    with pytest.raises(ValueError, match="at least 3"):
        fan_disc((0, 0, 0), outer[:2])
    with pytest.raises(ValueError, match="equal point counts"):
        ribbon_strip([(0, 0, 0), (1, 0, 0)], [(0, 1, 0)])
    with pytest.raises(ValueError, match="at least 2"):
        ribbon_strip([(0, 0, 0)], [(0, 1, 0)])


def test_write_obj_and_polyline_obj(tmp_path):
    m1 = fan_disc((0, 0, 0), [(1, 0, 0), (0, 1, 0), (-1, 0, 0)])
    m2 = ribbon_strip([(0, 0, 1), (1, 0, 1)], [(0, 1, 1), (1, 1, 1)])

    out_obj = tmp_path / "nested" / "scene.obj"
    export.write_obj({"disc": m1, "ribbon": m2}, str(out_obj))
    text = out_obj.read_text(encoding="utf-8")
    assert "o disc\n" in text
    assert "o ribbon\n" in text
    # Second mesh's face indices must be offset by len(m1.vertices) = 4
    assert "f 5 6 8 7\n" in text
    # No leftover temporary files
    assert [p.name for p in out_obj.parent.iterdir()] == ["scene.obj"]

    poly_obj = tmp_path / "nested2" / "path.obj"
    export.write_polyline_obj([(0, 0, 0), (1, 2, 3), (4, 5, 6)], str(poly_obj))
    poly_text = poly_obj.read_text(encoding="utf-8")
    assert "o ramp_path\n" in poly_text
    assert "l 1 2 3\n" in poly_text

    # Single point polyline must NOT emit an invalid `l ` line
    short_obj = tmp_path / "short.obj"
    export.write_polyline_obj([(0, 0, 0)], str(short_obj))
    assert "l " not in short_obj.read_text(encoding="utf-8")


def test_write_obj_validation_errors(tmp_path):
    bad_mesh = Mesh()
    bad_mesh.vertices.append((float("nan"), 0.0, 0.0))
    with pytest.raises(ValueError, match="non-finite"):
        export.write_obj({"bad": bad_mesh}, str(tmp_path / "bad.obj"))
    assert not (tmp_path / "bad.obj").exists()

    with pytest.raises(ValueError, match="empty"):
        export.write_obj({"   ": Mesh()}, str(tmp_path / "empty_name.obj"))


def test_write_3dm_with_mock_rhino3dm(tmp_path, monkeypatch):
    recorded = {"meshes": [], "written": None, "write_return": True}

    class FakeVertices:
        def __init__(self):
            self.items = []

        def Add(self, x, y, z):
            self.items.append((x, y, z))

    class FakeFaces:
        def __init__(self):
            self.items = []

        def AddFace(self, *args):
            self.items.append(args)

    class FakeNormals:
        def ComputeNormals(self):
            pass

    class FakeMesh:
        def __init__(self):
            self.Vertices = FakeVertices()
            self.Faces = FakeFaces()
            self.Normals = FakeNormals()

        def Compact(self):
            pass

    class FakeObjectAttributes:
        def __init__(self):
            self.Name = ""

    class FakeObjects:
        def AddMesh(self, mesh, attrs):
            recorded["meshes"].append((attrs.Name, mesh))

    class FakeFile3dm:
        def __init__(self):
            self.Objects = FakeObjects()

        def Write(self, path, version):
            recorded["written"] = (path, version)
            return recorded["write_return"]

    fake_r3d = types.ModuleType("rhino3dm")
    fake_r3d.File3dm = FakeFile3dm
    fake_r3d.Mesh = FakeMesh
    fake_r3d.ObjectAttributes = FakeObjectAttributes
    monkeypatch.setitem(sys.modules, "rhino3dm", fake_r3d)

    m_tri = fan_disc((0, 0, 0), [(1, 0, 0), (0, 1, 0), (-1, 0, 0)])
    m_quad = ribbon_strip([(0, 0, 0), (1, 0, 0)], [(0, 1, 0), (1, 1, 0)])
    out_3dm = tmp_path / "sub" / "model.3dm"
    export.write_3dm({"empty": Mesh(), "tris": m_tri, "quads": m_quad}, str(out_3dm))

    assert [name for name, _ in recorded["meshes"]] == ["tris", "quads"]
    assert len(recorded["meshes"][0][1].Faces.items) == 3
    assert len(recorded["meshes"][1][1].Faces.items) == 1
    assert recorded["written"] == (str(out_3dm), 0)

    # 5-gon face must fail clearly
    bad_poly = Mesh()
    for i in range(5):
        bad_poly.add_vertex(i, 0, 0)
    bad_poly.faces.append((0, 1, 2, 3, 4))
    with pytest.raises(ValueError, match="3 or 4"):
        export.write_3dm({"ngon": bad_poly}, str(tmp_path / "bad.3dm"))

    # Failed model.Write must raise OSError
    recorded["write_return"] = False
    with pytest.raises(OSError, match="Failed to write 3dm"):
        export.write_3dm({"tris": m_tri}, str(tmp_path / "fail.3dm"))
