# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Shared mesh work for applying trims: finding islands, preparing their UVs, and
writing fitted UVs back. Used by click-to-apply and by hotspotting."""

import math
from dataclasses import dataclass

import bmesh
import bpy
from bpy.props import BoolProperty, FloatProperty

from ..core.fit import NO_VARIATION, Variation, faces_to_unwrap, fit_island, inset_rect
from ..core.regions import effective_tile_axis
from ..props.access import image_size, region_rect, region_tile_axis

UV_MATCH = 1e-5


class IslandOptions:
    """Operator properties shared by every operator that works on islands.

    Use as a mixin: ``class TURKEY_OT_x(IslandOptions, bpy.types.Operator)``.
    """

    assign_material: BoolProperty(
        name="Assign material",
        description="Also assign the trim sheet's material to the faces",
        default=True,
    )
    use_split_angle: BoolProperty(
        name="Split at sharp edges",
        description="Treat faces meeting at a sharper angle than Split Angle as separate "
        "islands, even when their UVs are connected",
        default=False,
    )
    split_angle: FloatProperty(
        name="Split angle",
        description="Faces meeting at more than this angle are fitted separately",
        subtype="ANGLE",
        min=0.0,
        max=math.pi,
        default=math.radians(60.0),
    )

    def draw_island_options(self, layout) -> None:
        layout.prop(self, "assign_material")
        row = layout.row(heading="Split")
        row.prop(self, "use_split_angle", text="")
        sub = row.row()
        sub.active = self.use_split_angle
        sub.prop(self, "split_angle", text="Angle")

    def island_split_angle(self) -> float | None:
        return self.split_angle if self.use_split_angle else None


def _uv_close(a, b) -> bool:
    return abs(a[0] - b[0]) <= UV_MATCH and abs(a[1] - b[1]) <= UV_MATCH


def _loop_at(face: bmesh.types.BMFace, vert: bmesh.types.BMVert):
    for loop in face.loops:
        if loop.vert == vert:
            return loop
    return None


def uv_islands(faces: list, uv_layer, split_angle: float | None = None) -> list[list]:
    """Group faces into islands: faces joined by a non-seam edge whose UVs match on
    both sides. Faces with all-zero UVs (never unwrapped) are joined by mesh edges.

    With ``split_angle`` (radians), faces whose normals differ by more than that are
    never joined, as if the edge between them were a seam.
    """
    selected = set(faces)
    seen: set = set()
    islands = []
    for start in faces:
        if start in seen:
            continue
        seen.add(start)
        island = [start]
        stack = [start]
        while stack:
            face = stack.pop()
            for loop in face.loops:
                edge = loop.edge
                if edge.seam:
                    continue
                a, b = loop.vert, loop.link_loop_next.vert
                uv_a, uv_b = loop[uv_layer].uv, loop.link_loop_next[uv_layer].uv
                for other in edge.link_faces:
                    if other is face or other in seen or other not in selected:
                        continue
                    if split_angle is not None and face.normal.angle(other.normal, 0.0) > (
                        split_angle
                    ):
                        continue
                    la, lb = _loop_at(other, a), _loop_at(other, b)
                    if la is None or lb is None:
                        continue
                    if _uv_close(uv_a, la[uv_layer].uv) and _uv_close(uv_b, lb[uv_layer].uv):
                        seen.add(other)
                        island.append(other)
                        stack.append(other)
        islands.append(island)
    return islands


def island_uvs(island: list, uv_layer) -> list[list[tuple[float, float]]]:
    return [[tuple(loop[uv_layer].uv) for loop in face.loops] for face in island]


def _unwrap_faces(mesh, face_indices: set[int]) -> None:
    """Unwrap just these faces with Blender's unwrapper, keeping the user's selection."""
    bm = bmesh.from_edit_mesh(mesh)
    bm.faces.ensure_lookup_table()
    previous = [f.index for f in bm.faces if f.select]
    for face in bm.faces:
        face.select_set(face.index in face_indices)
    bmesh.update_edit_mesh(mesh)
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.0)
    bm = bmesh.from_edit_mesh(mesh)
    bm.faces.ensure_lookup_table()
    for face in bm.faces:
        face.select_set(False)
    for index in previous:
        bm.faces[index].select_set(True)
    bmesh.update_edit_mesh(mesh)


@dataclass
class PreparedIslands:
    bm: bmesh.types.BMesh
    uv_layer: object
    islands: list[list[int]]  # face indices; look faces up again via bm.faces

    def faces(self, island: list[int]) -> list:
        return [self.bm.faces[i] for i in island]


def prepare_islands(mesh, split_angle: float | None) -> PreparedIslands | str:
    """Islands of the selected faces, with usable UVs. A message string on failure.

    Faces whose UVs can't be fitted as they are (never unwrapped, collapsed by an
    extrude, turned over or crossing themselves; see ``core.fit.faces_to_unwrap``) are
    unwrapped with Blender's unwrapper first, and the islands are found again.
    """
    bm = bmesh.from_edit_mesh(mesh)
    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    faces = [f for f in bm.faces if f.select]
    if not faces:
        return "Select the faces to apply the trim to"

    bm.normal_update()
    bm.faces.ensure_lookup_table()
    # First unwrap the broken faces together, so a run of them (such as the sides of
    # an extrude) stays connected. Unwrapping a closed-off group in one go can still
    # leave a face crossing itself, so any face still broken is unwrapped on its own.
    for together in (True, False):
        broken = _broken_faces(faces, uv_layer, split_angle)
        if not broken:
            break
        for group in [broken] if together else [{index} for index in sorted(broken)]:
            _unwrap_faces(mesh, group)
        bm = bmesh.from_edit_mesh(mesh)
        bm.normal_update()
        bm.faces.ensure_lookup_table()
        uv_layer = bm.loops.layers.uv.active
        faces = [f for f in bm.faces if f.select]
    islands = [[f.index for f in isl] for isl in uv_islands(faces, uv_layer, split_angle)]
    return PreparedIslands(bm, uv_layer, islands)


def _broken_faces(faces: list, uv_layer, split_angle: float | None) -> set[int]:
    broken = set()
    for island in uv_islands(faces, uv_layer, split_angle):
        uvs = island_uvs(island, uv_layer)
        areas = [face.calc_area() for face in island]
        broken.update(island[i].index for i in faces_to_unwrap(uvs, areas))
    return broken


def material_slot_index(obj, material) -> int | None:
    if obj.active_material == material:
        return obj.active_material_index
    for index, slot in enumerate(obj.material_slots):
        if slot.material == material:
            return index
    return None


def edge_lengths(faces: list, matrix) -> list[list[float]]:
    """World-space length of each face's edge from loop i to loop i + 1, matching the
    layout of ``island_uvs``. Fitting uses these for the island's real proportions."""
    lengths = []
    for face in faces:
        coords = [matrix @ loop.vert.co for loop in face.loops]
        count = len(coords)
        lengths.append([(coords[(i + 1) % count] - coords[i]).length for i in range(count)])
    return lengths


def fit_faces(
    prepared: PreparedIslands,
    island: list[int],
    sheet,
    region,
    slot,
    matrix,
    variation: Variation = NO_VARIATION,
) -> None:
    """Fit one island into a region, and assign the material slot if given. ``matrix``
    is the object's world matrix, so object scale counts towards real proportions."""
    size = image_size(sheet)
    tile_axis = effective_tile_axis(region_rect(region), region_tile_axis(region), size)
    pad_u = sheet.padding_px / size[0] if size[0] else 0.0
    pad_v = sheet.padding_px / size[1] if size[1] else 0.0
    target = inset_rect(region_rect(region), pad_u, pad_v, tile_axis)

    faces = prepared.faces(island)
    uv_layer = prepared.uv_layer
    fitted = fit_island(
        island_uvs(faces, uv_layer),
        target,
        tile_axis,
        region.allow_rotate,
        region.allow_flip,
        edge_lengths=edge_lengths(faces, matrix),
        sheet_size=tuple(sheet.physical_size),
        variation=variation,
    )
    for face, uvs in zip(faces, fitted, strict=True):
        for loop, uv in zip(face.loops, uvs, strict=True):
            loop[uv_layer].uv = uv
        if slot is not None:
            face.material_index = slot


def poll_edit_sheet(cls, context, sheet) -> bool:
    if context.mode != "EDIT_MESH":
        cls.poll_message_set("Needs a mesh in Edit Mode")
        return False
    if sheet is None:
        cls.poll_message_set("The active material has no trim sheet")
        return False
    if not len(sheet.regions):
        cls.poll_message_set("The trim sheet has no regions")
        return False
    return True


def plural(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"
