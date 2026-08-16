"""Surrogate for build_residential_massing. v8 used
Brep.CreateFromOffsetFace (not available in rhino3dm) to push each
riser face into a uniform-depth block, signed so the block goes INTO
the hillside (away from the open terrace void) rather than out over
open air.

This surrogate displaces each riser ring_strip's vertices inward
(toward the center axis, horizontally) by residential_depth and
connects original + displaced rings into an open shell -- same
"uniform-depth offset, diagnostic massing only" contract v8's own
docstring/NOTES section already states (not a solid, not
collision-checked against neighboring levels).
"""

import math
from .mesh import Mesh


def _inward_displace(pts, center_pt, depth):
    cx, cy, _ = center_pt
    out = []
    for x, y, z in pts:
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy)
        if d < 1e-9:
            out.append((x, y, z))
            continue
        ux, uy = dx / d, dy / d
        out.append((x - ux * depth, y - uy * depth, z))
    return out


def build_residential_massing(riser_rings, residential_depth, center_pt):
    """riser_rings: list of (inner_pts_i, outer_pts_ip1) pairs, the same
    point rings terraces.build_terrace_domain used to build each riser
    ring_strip (so massing tracks the exact riser geometry)."""
    blocks = []
    if residential_depth <= 0.0:
        return blocks

    for inner_pts, outer_pts in riser_rings:
        n = len(inner_pts)
        front = Mesh()
        f_in = [front.add_vertex(*p) for p in inner_pts]
        f_out = [front.add_vertex(*p) for p in outer_pts]
        for i in range(n):
            j = (i + 1) % n
            front.add_quad(f_in[i], f_out[i], f_out[j], f_in[j])

        inner_disp = _inward_displace(inner_pts, center_pt, residential_depth)
        outer_disp = _inward_displace(outer_pts, center_pt, residential_depth)
        back = Mesh()
        b_in = [back.add_vertex(*p) for p in inner_disp]
        b_out = [back.add_vertex(*p) for p in outer_disp]
        for i in range(n):
            j = (i + 1) % n
            back.add_quad(b_in[j], b_out[j], b_out[i], b_in[i])  # reversed winding

        shell = Mesh()
        shell.extend(front)
        shell.extend(back)
        blocks.append(shell)

    return blocks
