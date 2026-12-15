# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Apply a trim region to the selected faces: the "paint by numbers" operators."""

import bmesh
import bpy
from bpy.props import IntProperty

from ..core.fit import region_at
from ..props.access import active_material, active_sheet, shown_regions
from ..props.updates import tag_image_editors
from .islands import (
    IslandOptions,
    fit_faces,
    material_slot_index,
    plural,
    poll_edit_sheet,
    prepare_islands,
)


def apply_region(
    context, region_index: int, assign_material: bool, split_angle: float | None
) -> tuple[set, str, str]:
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

    prepared = prepare_islands(obj.data, split_angle)
    if isinstance(prepared, str):
        return {"CANCELLED"}, "WARNING", prepared

    slot = material_slot_index(obj, material) if assign_material else None
    for island in prepared.islands:
        fit_faces(prepared, island, sheet, region, slot, obj.matrix_world)

    bmesh.update_edit_mesh(obj.data)
    tag_image_editors(context)
    return (
        {"FINISHED"},
        "INFO",
        f'Applied "{region.name}" to {plural(len(prepared.islands), "island")}',
    )


class TURKEY_OT_apply_region(IslandOptions, bpy.types.Operator):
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

    @classmethod
    def poll(cls, context):
        return poll_edit_sheet(cls, context, active_sheet(context))

    def draw(self, context):
        self.draw_island_options(self.layout)

    def execute(self, context):
        sheet = active_sheet(context)
        index = sheet.active_region_index if self.region_index < 0 else self.region_index
        result, level, message = apply_region(
            context, index, self.assign_material, self.island_split_angle()
        )
        self.report({level}, message)
        return result


class TURKEY_OT_apply_region_at_cursor(IslandOptions, bpy.types.Operator):
    bl_idname = "turkey.apply_region_at_cursor"
    bl_label = "Apply trim at cursor"
    bl_description = "Fit the selected faces' UVs into the trim region under the cursor"
    bl_options = {"REGISTER", "UNDO"}

    region_index: IntProperty(name="Region", default=-1, min=-1, options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        if context.area is None or context.area.type != "IMAGE_EDITOR":
            return False
        return poll_edit_sheet(cls, context, active_sheet(context))

    def draw(self, context):
        self.draw_island_options(self.layout)

    def invoke(self, context, event):
        sheet = active_sheet(context)
        u, v = context.region.view2d.region_to_view(event.mouse_region_x, event.mouse_region_y)
        indices, rects = shown_regions(sheet)
        hit = region_at(rects, u, v)
        if hit is None:
            # Not over a shown region: ignore the click. Passing it on would reach the UV
            # editor's own select, which deselects every face when clicking empty space.
            return {"CANCELLED"}
        index = indices[hit]
        self.region_index = index
        sheet.active_region_index = index
        return self.execute(context)

    def execute(self, context):
        if self.region_index < 0:
            self.report({"WARNING"}, "Click on a trim region")
            return {"CANCELLED"}
        result, level, message = apply_region(
            context, self.region_index, self.assign_material, self.island_split_angle()
        )
        self.report({level}, message)
        return result


classes = (TURKEY_OT_apply_region, TURKEY_OT_apply_region_at_cursor)
