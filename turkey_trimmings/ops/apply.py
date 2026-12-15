# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Apply a trim region to the selected faces: the "paint by numbers" operators."""

import bmesh
import bpy
from bpy.props import BoolProperty, IntProperty

from ..core.fit import fit_island, inset_rect, island_area, region_at
from ..core.regions import effective_tile_axis
from ..props.access import (
    active_material,
    active_sheet,
    image_size,
    region_rect,
    region_tile_axis,
)
from ..props.updates import tag_image_editors

UV_MATCH = 1e-5
MIN_ISLAND_AREA = 1e-10


def _uv_close(a, b) -> bool:
    return abs(a[0] - b[0]) <= UV_MATCH and abs(a[1] - b[1]) <= UV_MATCH


def _loop_at(face: bmesh.types.BMFace, vert: bmesh.types.BMVert):
    for loop in face.loops:
        if loop.vert == vert:
            return loop
    return None


def uv_islands(faces: list, uv_layer) -> list[list]:
    """Group faces into islands: faces joined by a non-seam edge whose UVs match on
    both sides. Faces with all-zero UVs (never unwrapped) are joined by mesh edges."""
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
                    la, lb = _loop_at(other, a), _loop_at(other, b)
                    if la is None or lb is None:
                        continue
                    if _uv_close(uv_a, la[uv_layer].uv) and _uv_close(uv_b, lb[uv_layer].uv):
                        seen.add(other)
                        island.append(other)
                        stack.append(other)
        islands.append(island)
    return islands


def _island_uvs(island: list, uv_layer) -> list[list[tuple[float, float]]]:
    return [[tuple(loop[uv_layer].uv) for loop in face.loops] for face in island]


def _unwrap_faces(context, mesh, face_indices: set[int]) -> None:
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


def _material_slot_index(obj, material) -> int | None:
    if obj.active_material == material:
        return obj.active_material_index
    for index, slot in enumerate(obj.material_slots):
        if slot.material == material:
            return index
    return None


def apply_region(context, region_index: int, assign_material: bool) -> tuple[set, str, str]:
    """Fit the selected faces of the edit object into a region.

    Returns (operator result, report level, message).
    """
    obj = context.edit_object
    material = active_material(context)
    sheet = active_sheet(context)
    if obj is None or obj.type != "MESH" or sheet is None:
        return {"CANCELLED"}, "ERROR", "Needs a mesh in Edit Mode with a trim sheet material"
    if not 0 <= region_index < len(sheet.regions):
        return {"CANCELLED"}, "ERROR", "No such region"
    region = sheet.regions[region_index]

    mesh = obj.data
    bm = bmesh.from_edit_mesh(mesh)
    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    faces = [f for f in bm.faces if f.select]
    if not faces:
        return {"CANCELLED"}, "WARNING", "Select the faces to apply the trim to"

    bm.faces.ensure_lookup_table()
    islands = [[f.index for f in island] for island in uv_islands(faces, uv_layer)]
    blank = {
        index
        for island in islands
        if island_area(_island_uvs([bm.faces[i] for i in island], uv_layer)) < MIN_ISLAND_AREA
        for index in island
    }
    if blank:
        _unwrap_faces(context, mesh, blank)
        bm = bmesh.from_edit_mesh(mesh)
        bm.faces.ensure_lookup_table()
        uv_layer = bm.loops.layers.uv.active

    size = image_size(sheet)
    tile_axis = effective_tile_axis(region_rect(region), region_tile_axis(region), size)
    pad_u = sheet.padding_px / size[0] if size[0] else 0.0
    pad_v = sheet.padding_px / size[1] if size[1] else 0.0
    target = inset_rect(region_rect(region), pad_u, pad_v, tile_axis)

    slot = _material_slot_index(obj, material) if assign_material else None
    for island in islands:
        island_faces = [bm.faces[i] for i in island]
        fitted = fit_island(
            _island_uvs(island_faces, uv_layer),
            target,
            tile_axis,
            region.allow_rotate,
            region.allow_flip,
        )
        for face, uvs in zip(island_faces, fitted, strict=True):
            for loop, uv in zip(face.loops, uvs, strict=True):
                loop[uv_layer].uv = uv
            if slot is not None:
                face.material_index = slot

    bmesh.update_edit_mesh(mesh)
    tag_image_editors(context)
    count = len(islands)
    noun = "island" if count == 1 else "islands"
    return {"FINISHED"}, "INFO", f'Applied "{region.name}" to {count} {noun}'


def _poll(cls, context) -> bool:
    if context.mode != "EDIT_MESH":
        cls.poll_message_set("Needs a mesh in Edit Mode")
        return False
    sheet = active_sheet(context)
    if sheet is None:
        cls.poll_message_set("The active material has no trim sheet")
        return False
    if not len(sheet.regions):
        cls.poll_message_set("The trim sheet has no regions")
        return False
    return True


class TURKEY_OT_apply_region(bpy.types.Operator):
    bl_idname = "turkey.apply_region"
    bl_label = "Apply to selected faces"
    bl_description = "Fit the selected faces' UVs into a trim region"
    bl_options = {"REGISTER", "UNDO"}

    region_index: IntProperty(
        name="Region",
        description="Index of the region to apply. -1 means the active region",
        default=-1,
        min=-1,
        options={"SKIP_SAVE"},
    )
    assign_material: BoolProperty(
        name="Assign material",
        description="Also assign the trim sheet's material to the faces",
        default=True,
    )

    @classmethod
    def poll(cls, context):
        return _poll(cls, context)

    def execute(self, context):
        sheet = active_sheet(context)
        index = sheet.active_region_index if self.region_index < 0 else self.region_index
        result, level, message = apply_region(context, index, self.assign_material)
        self.report({level}, message)
        return result


class TURKEY_OT_apply_region_at_cursor(bpy.types.Operator):
    bl_idname = "turkey.apply_region_at_cursor"
    bl_label = "Apply trim at cursor"
    bl_description = "Fit the selected faces' UVs into the trim region under the cursor"
    bl_options = {"REGISTER", "UNDO"}

    region_index: IntProperty(name="Region", default=-1, min=-1, options={"HIDDEN", "SKIP_SAVE"})
    assign_material: BoolProperty(
        name="Assign material",
        description="Also assign the trim sheet's material to the faces",
        default=True,
    )

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "IMAGE_EDITOR" and _poll(
            cls, context
        )

    def invoke(self, context, event):
        sheet = active_sheet(context)
        u, v = context.region.view2d.region_to_view(event.mouse_region_x, event.mouse_region_y)
        index = region_at([region_rect(r) for r in sheet.regions], u, v)
        if index is None:
            # Not over a region: let the click fall through to other tools/keymaps.
            return {"PASS_THROUGH"}
        self.region_index = index
        sheet.active_region_index = index
        return self.execute(context)

    def execute(self, context):
        if self.region_index < 0:
            self.report({"WARNING"}, "Click on a trim region")
            return {"CANCELLED"}
        result, level, message = apply_region(context, self.region_index, self.assign_material)
        self.report({level}, message)
        return result


classes = (TURKEY_OT_apply_region, TURKEY_OT_apply_region_at_cursor)
