"""Minimal indexed-mesh container -- stand-in for RhinoCommon's Mesh
class, just enough to accumulate vertices/faces and export to OBJ/.3dm.
"""

import math


class Mesh:
    def __init__(self):
        self.vertices = []  # list of (x, y, z)
        self.faces = []     # list of 3- or 4-tuples of vertex indices

    def add_vertex(self, x, y, z):
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
            raise ValueError(f"Non-finite vertex coordinates: ({x}, {y}, {z})")
        self.vertices.append((float(x), float(y), float(z)))
        return len(self.vertices) - 1

    def _validate_indices(self, indices):
        n = len(self.vertices)
        for idx in indices:
            if isinstance(idx, bool) or not isinstance(idx, int) or idx < 0 or idx >= n:
                raise ValueError(f"Face vertex index {idx!r} out of range [0, {n})")

    def add_quad(self, a, b, c, d):
        self._validate_indices((a, b, c, d))
        self.faces.append((a, b, c, d))

    def add_tri(self, a, b, c):
        self._validate_indices((a, b, c))
        self.faces.append((a, b, c))

    def extend(self, other):
        """Append another Mesh's geometry, offsetting face indices."""
        other_verts = list(other.vertices)
        other_faces = list(other.faces)
        offset = len(self.vertices)
        self.vertices.extend(other_verts)
        for face in other_faces:
            self.faces.append(tuple(i + offset for i in face))

    def __len__(self):
        return len(self.faces)


def ring_strip(outer_pts, inner_pts, mesh=None):
    """Quad strip between two closed point rings of equal length
    (outer[i]-outer[i+1]-inner[i+1]-inner[i]), matching v8's
    outer/inner loft winding. Rings need not be at the same Z --
    this also serves as the riser loft (inner_i -> outer_{i+1})."""
    n = len(outer_pts)
    if len(inner_pts) != n:
        raise ValueError(
            f"ring_strip requires equal ring lengths (got {n} and {len(inner_pts)})"
        )
    if n < 3:
        raise ValueError(f"ring_strip requires rings with at least 3 vertices (got {n})")
    if mesh is None:
        mesh = Mesh()
    o_idx = [mesh.add_vertex(*p) for p in outer_pts]
    i_idx = [mesh.add_vertex(*p) for p in inner_pts]
    for i in range(n):
        j = (i + 1) % n
        mesh.add_quad(o_idx[i], o_idx[j], i_idx[j], i_idx[i])
    return mesh


def fan_disc(center_pt, ring_pts, mesh=None):
    """Triangle fan from center to a closed ring -- surrogate for
    Brep.CreatePlanarBreps on a single planar boundary curve."""
    n = len(ring_pts)
    if n < 3:
        raise ValueError(f"fan_disc requires a ring with at least 3 vertices (got {n})")
    if mesh is None:
        mesh = Mesh()
    c_idx = mesh.add_vertex(*center_pt)
    r_idx = [mesh.add_vertex(*p) for p in ring_pts]
    for i in range(n):
        j = (i + 1) % n
        mesh.add_tri(c_idx, r_idx[i], r_idx[j])
    return mesh


def ribbon_strip(left_pts, right_pts, mesh=None):
    """Open quad strip along a path -- surrogate for the ramp ribbon
    mesh v8 builds directly from left/right vertex pairs."""
    if len(left_pts) != len(right_pts):
        raise ValueError(
            f"ribbon_strip requires equal point counts (got {len(left_pts)} and {len(right_pts)})"
        )
    if len(left_pts) < 2:
        raise ValueError(
            f"ribbon_strip requires at least 2 cross-sections (got {len(left_pts)})"
        )
    if mesh is None:
        mesh = Mesh()
    idx = [
        (mesh.add_vertex(*left_pt), mesh.add_vertex(*right_pt))
        for left_pt, right_pt in zip(left_pts, right_pts)
    ]
    for i in range(len(idx) - 1):
        a, b = idx[i]
        c, d = idx[i + 1]
        mesh.add_quad(a, b, d, c)
    return mesh
