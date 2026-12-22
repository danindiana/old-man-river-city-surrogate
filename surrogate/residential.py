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

from .mesh import Mesh, ring_strip


def _inward_displace(pts, center_pt, depth):
    cx, cy, _ = center_pt
    out = []
    for x, y, z in pts:
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy)
        if d < 1e-9:
            out.append((cx, cy, z))
            continue
        step = min(depth, d)
        ux, uy = dx / d, dy / d
        out.append((x - ux * step, y - uy * step, z))
    return out


def build_residential_massing(riser_rings, residential_depth, center_pt):
    """riser_rings: list of (inner_pts_i, outer_pts_ip1) pairs, the same
    point rings terraces.build_terrace_domain used to build each riser
    ring_strip (so massing tracks the exact riser geometry)."""
    if (
        isinstance(residential_depth, bool)
        or not isinstance(residential_depth, (int, float))
        or not math.isfinite(residential_depth)
        or residential_depth < 0.0
    ):
        raise ValueError("residential_depth must be a finite number >= 0")

    blocks = []
    if residential_depth == 0.0:
        return blocks

    for inner_pts, outer_pts in riser_rings:
        if len(inner_pts) != len(outer_pts) or len(inner_pts) < 3:
            raise ValueError(
                "Each riser ring pair must have matching lengths >= 3 "
                f"(got {len(inner_pts)} and {len(outer_pts)})"
            )
        front = ring_strip(outer_pts, inner_pts)

        inner_disp = _inward_displace(inner_pts, center_pt, residential_depth)
        outer_disp = _inward_displace(outer_pts, center_pt, residential_depth)
        back = ring_strip(inner_disp, outer_disp)

        shell = Mesh()
        shell.extend(front)
        shell.extend(back)
        blocks.append(shell)

    return blocks
