"""Offline tests for render_utils, render_scene, render_extra, and render_section_diagram."""

import importlib
import math
import sys
import types

import pytest

import render_section_diagram
from surrogate import render_utils as ru


# ------------------------------------------------------------------
# Pure-Python render_utils tests
# ------------------------------------------------------------------

def test_parse_render_args():
    assert ru.parse_render_args(
        ["blender", "--background", "--python", "render_scene.py", "--", "a.obj", "out"]
    ) == ("a.obj", "out")
    assert ru.parse_render_args(["render_scene.py", "a.obj", "out"]) == ("a.obj", "out")

    with pytest.raises(ValueError, match="Expected"):
        ru.parse_render_args(["blender", "--", "only_one.obj"])
    with pytest.raises(ValueError, match="Expected"):
        ru.parse_render_args(["render_scene.py"])
    with pytest.raises(ValueError, match="non-empty"):
        ru.parse_render_args(["render_scene.py", "", "out"])


def test_compute_bounds_and_scene_views():
    min_v, max_v = ru.compute_bounds([(-10, -20, 0), (30, 40, 50)])
    assert min_v == [-10.0, -20.0, 0.0]
    assert max_v == [30.0, 40.0, 50.0]

    views = ru.compute_scene_views(min_v, max_v)
    assert set(views) == {"top", "oblique", "front"}
    assert views["top"]["ortho"] is True
    assert views["top"]["ortho_scale"] > 0
    assert views["front"]["ortho"] is True
    assert views["oblique"]["look_at"] == (10.0, 10.0, 25.0)

    with pytest.raises(ValueError, match="no mesh geometry"):
        ru.compute_bounds([])
    with pytest.raises(ValueError, match="Non-finite"):
        ru.compute_bounds([(0.0, float("nan"), 0.0)])


def test_ribbon_centerline_and_extra_views():
    verts = [(0, 0, 0), (0, 2, 0), (10, 0, 1), (10, 2, 1), (20, 0, 2)]
    centerline = ru.extract_ribbon_centerline(verts)
    assert centerline == [(0.0, 1.0, 0.0), (10.0, 1.0, 1.0)]

    assert ru.compute_closeup_view([]) is None
    closeup = ru.compute_closeup_view(verts)
    assert closeup is not None
    assert closeup["lens"] == 45
    assert closeup["span"] > 0

    assert ru.compute_flythrough_view(centerline) is None
    long_pts = [(float(i), 0.0, float(i) * 0.05) for i in range(120)]
    fly = ru.compute_flythrough_view(long_pts)
    assert fly is not None
    assert fly["location"] == (10.0, 0.0, 15.5)
    assert fly["look_at"] == (100.0, 0.0, 5.0)


# ------------------------------------------------------------------
# Mock Blender harness for render_scene.py and render_extra.py
# ------------------------------------------------------------------

def _install_fake_blender(monkeypatch, include_ramp_ribbon=True, include_mesh=True):
    class FakeVector:
        def __init__(self, coords):
            self.x, self.y, self.z = float(coords[0]), float(coords[1]), float(coords[2])

        def __getitem__(self, idx):
            return (self.x, self.y, self.z)[idx]

        def __sub__(self, other):
            return FakeVector((self.x - other.x, self.y - other.y, self.z - other.z))

        @property
        def length(self):
            return math.sqrt(self.x ** 2 + self.y ** 2 + self.z ** 2)

        def to_track_quat(self, _track, _up):
            return types.SimpleNamespace(to_euler=lambda: (0.1, 0.2, 0.3))

    class FakeMatrix:
        def __matmul__(self, vec):
            return FakeVector((vec.x, vec.y, vec.z))

    class FakeDataCollection(list):
        def __init__(self, factory=None):
            super().__init__()
            self._factory = factory

        def new(self, *args, **kwargs):
            item = self._factory(*args, **kwargs)
            self.append(item)
            return item

        def get(self, name):
            for item in self:
                if getattr(item, "name", None) == name:
                    return item
            return None

        def remove(self, item, **_kwargs):
            if item in self:
                super().remove(item)

    class FakeObj:
        def __init__(self, name, obj_type="MESH", object_data=None):
            self.name = name
            self.type = obj_type
            self.data = object_data or types.SimpleNamespace(materials=[], vertices=[])
            self.matrix_world = FakeMatrix()
            self.bound_box = [
                (-10, -10, 0), (10, -10, 0), (10, 10, 0), (-10, 10, 0),
                (-10, -10, 5), (10, -10, 5), (10, 10, 5), (-10, 10, 5),
            ]
            self.location = (0, 0, 0)
            self.rotation_euler = (0, 0, 0)

    def make_material(name):
        bsdf = types.SimpleNamespace(inputs={
            "Base Color": types.SimpleNamespace(default_value=None),
            "Roughness": types.SimpleNamespace(default_value=None),
        })
        return types.SimpleNamespace(
            name=name, users=0, use_nodes=False,
            node_tree=types.SimpleNamespace(nodes={"Principled BSDF": bsdf}),
        )

    def make_light(name, type="SUN"):
        return types.SimpleNamespace(name=name, type=type, energy=1.0, users=0)

    def make_camera(name):
        return types.SimpleNamespace(
            name=name, type="PERSP", clip_start=0.1, clip_end=100.0,
            ortho_scale=1.0, lens=50.0, users=0,
        )

    def make_world(name):
        bg = types.SimpleNamespace(inputs=[
            types.SimpleNamespace(default_value=None),
            types.SimpleNamespace(default_value=None),
        ])
        return types.SimpleNamespace(
            name=name, use_nodes=False,
            node_tree=types.SimpleNamespace(nodes={"Background": bg}),
        )

    def make_object(name, object_data=None):
        return FakeObj(name, obj_type="OTHER", object_data=object_data)

    state = {"rendered_files": [], "imported": []}

    data = types.SimpleNamespace(
        objects=FakeDataCollection(make_object),
        meshes=FakeDataCollection(lambda name: types.SimpleNamespace(name=name, users=0)),
        materials=FakeDataCollection(make_material),
        lights=FakeDataCollection(make_light),
        cameras=FakeDataCollection(make_camera),
        worlds=FakeDataCollection(make_world),
    )

    scene = types.SimpleNamespace(
        world=None,
        camera=None,
        render=types.SimpleNamespace(
            engine="", resolution_x=0, resolution_y=0, filepath=""
        ),
        eevee=types.SimpleNamespace(taa_render_samples=0),
    )

    context = types.SimpleNamespace(
        scene=scene,
        collection=types.SimpleNamespace(
            objects=types.SimpleNamespace(link=lambda _o: None)
        ),
    )

    def fake_delete(**_kwargs):
        data.objects.clear()

    def fake_import_obj(**kwargs):
        state["imported"].append(kwargs)
        if include_mesh:
            data.objects.append(FakeObj("ext_treads.001"))
        if include_ramp_ribbon:
            verts = []
            for i in range(130):
                verts.append(types.SimpleNamespace(co=FakeVector((float(i), -2.0, i * 0.05))))
                verts.append(types.SimpleNamespace(co=FakeVector((float(i), 2.0, i * 0.05))))
            ribbon = FakeObj(
                "ramp_ribbon",
                object_data=types.SimpleNamespace(materials=[], vertices=verts),
            )
            data.objects.append(ribbon)

    def fake_render(write_still=False):
        if write_still:
            state["rendered_files"].append(scene.render.filepath)

    ops = types.SimpleNamespace(
        object=types.SimpleNamespace(select_all=lambda **_kw: None, delete=fake_delete),
        import_scene=types.SimpleNamespace(obj=fake_import_obj),
        render=types.SimpleNamespace(render=fake_render),
    )

    fake_bpy = types.ModuleType("bpy")
    fake_bpy.data = data
    fake_bpy.context = context
    fake_bpy.ops = ops

    fake_mathutils = types.ModuleType("mathutils")
    fake_mathutils.Vector = FakeVector

    monkeypatch.setitem(sys.modules, "bpy", fake_bpy)
    monkeypatch.setitem(sys.modules, "mathutils", fake_mathutils)
    return fake_bpy, state


def test_render_scene_and_extra_with_mock_blender(tmp_path, monkeypatch):
    fake_bpy, state = _install_fake_blender(monkeypatch)
    # Seed an unused orphan mesh & material to verify clear_scene purges them
    fake_bpy.data.meshes.new("orphan_mesh")
    fake_bpy.data.materials.new("orphan_mat")

    sys.modules.pop("render_scene", None)
    sys.modules.pop("render_extra", None)
    render_scene = importlib.import_module("render_scene")
    render_extra = importlib.import_module("render_extra")

    out_dir = tmp_path / "renders"
    render_scene.main(["blender", "--", "model.obj", str(out_dir)])
    assert len(state["rendered_files"]) == 3
    assert any(p.endswith("01_top_plan.png") for p in state["rendered_files"])
    assert any(p.endswith("02_oblique.png") for p in state["rendered_files"])
    assert any(p.endswith("03_front_elevation.png") for p in state["rendered_files"])
    assert state["imported"][0]["axis_up"] == "Z"
    assert state["imported"][0]["axis_forward"] == "-Y"

    # Camera error guards
    with pytest.raises(ValueError, match="look_at or rotation_euler"):
        render_scene.add_camera("BadCam", (0, 0, 0))
    with pytest.raises(ValueError, match="must not coincide"):
        render_scene.add_camera("ZeroDirCam", (1, 2, 3), look_at=(1, 2, 3))

    state["rendered_files"].clear()
    render_extra.main(["blender", "--", "model.obj", str(out_dir)])
    assert len(state["rendered_files"]) == 2
    assert any(p.endswith("04_ramp_closeup.png") for p in state["rendered_files"])
    assert any(p.endswith("06_ramp_flythrough.png") for p in state["rendered_files"])


def test_render_scene_raises_on_empty_scene(tmp_path, monkeypatch):
    _install_fake_blender(monkeypatch, include_ramp_ribbon=False, include_mesh=False)
    sys.modules.pop("render_scene", None)
    render_scene = importlib.import_module("render_scene")
    with pytest.raises(ValueError, match="no mesh geometry"):
        render_scene.main(["blender", "--", "empty.obj", str(tmp_path)])


# ------------------------------------------------------------------
# render_section_diagram tests
# ------------------------------------------------------------------

def test_staircase_geometry_and_validation():
    rs, zs = render_section_diagram.staircase([100.0, 80.0, 60.0], 0.0, 10.0, 8.0, shrinking=True)
    assert rs == [100.0, 92.0, 80.0, 80.0, 72.0, 60.0, 60.0, 52.0]
    assert zs == [0.0, 0.0, 5.0, 5.0, 5.0, 10.0, 10.0, 10.0]

    with pytest.raises(ValueError, match="at least 2"):
        render_section_diagram.staircase([100.0], 0.0, 10.0, 8.0, shrinking=True)


def test_render_section_writes_and_closes_figure(tmp_path, monkeypatch, fuller_preset):
    closed = []
    saved = []

    class FakeAxes:
        def plot(self, *args, **kwargs):
            pass

        def axhline(self, *args, **kwargs):
            pass

        def text(self, *args, **kwargs):
            pass

        def set_xlabel(self, *args, **kwargs):
            pass

        def set_ylabel(self, *args, **kwargs):
            pass

        def set_title(self, *args, **kwargs):
            pass

        def set_xlim(self, *args, **kwargs):
            pass

        def set_ylim(self, *args, **kwargs):
            pass

        def set_aspect(self, *args, **kwargs):
            pass

        def legend(self, *args, **kwargs):
            pass

        def grid(self, *args, **kwargs):
            pass

    class FakeFigure:
        def tight_layout(self):
            pass

        def savefig(self, path):
            saved.append(path)
            with open(path, "wb") as handle:
                handle.write(b"\x89PNG\r\n\x1a\n")

    fake_plt = types.ModuleType("matplotlib.pyplot")
    fake_plt.subplots = lambda **_kw: (FakeFigure(), FakeAxes())
    fake_plt.close = lambda fig: closed.append(fig)

    fake_mpl = types.ModuleType("matplotlib")
    fake_mpl.use = lambda _backend: None
    fake_mpl.pyplot = fake_plt

    monkeypatch.setitem(sys.modules, "matplotlib", fake_mpl)
    monkeypatch.setitem(sys.modules, "matplotlib.pyplot", fake_plt)
    monkeypatch.setattr(
        render_section_diagram,
        "build_fuller_hybrid_surrogate",
        lambda _preset: ({}, [(800.0, 0.0, 0.0), (402.0, 0.0, 152.4)], {}),
    )

    out_png = tmp_path / "deep" / "section.png"
    written = render_section_diagram.render_section(preset=fuller_preset, out_path=str(out_png))
    assert written == str(out_png)
    assert out_png.is_file()
    assert saved == [str(out_png)]
    assert len(closed) == 1
