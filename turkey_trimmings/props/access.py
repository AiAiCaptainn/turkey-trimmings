# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Helpers for finding and editing trim sheet data.

Look data up again on every call. Never cache the returned objects across operator
calls, undo steps or file loads (AGENTS.md section 4.7).
"""

from collections.abc import Iterable

import bpy

from ..core.regions import Rect, TileAxis
from .types import TurkeyTrimRegion, TurkeyTrimSheet, TurkeyTrimZone


def active_material(context: bpy.types.Context) -> bpy.types.Material | None:
    """The material shown in the Properties editor, else the active object's material."""
    material = getattr(context, "material", None)
    if material is not None:
        return material
    obj = getattr(context, "object", None)
    return obj.active_material if obj is not None else None


def active_sheet(context: bpy.types.Context) -> TurkeyTrimSheet | None:
    material = active_material(context)
    if material is None or not material.turkey_trim.is_trim_sheet:
        return None
    return material.turkey_trim


def is_editable(material: bpy.types.Material | None) -> bool:
    """Linked (library) materials are read-only."""
    return material is not None and material.library is None


def store_fields(group: bpy.types.PropertyGroup, names: Iterable[str]) -> None:
    """Write fields explicitly, so later changes of default don't alter this data."""
    for name in names:
        setattr(group, name, getattr(group, name))


def allocate_uid(sheet: TurkeyTrimSheet) -> int:
    uid = sheet.next_uid
    sheet.next_uid = uid + 1
    return uid


def zone_by_uid(sheet: TurkeyTrimSheet, uid: int) -> TurkeyTrimZone | None:
    if uid == 0:
        return None
    for zone in sheet.zones:
        if zone.uid == uid:
            return zone
    return None


def region_shown(sheet: TurkeyTrimSheet, region: TurkeyTrimRegion) -> bool:
    """False when the region's zone is hidden. Regions without a zone are always shown."""
    zone = zone_by_uid(sheet, region.zone_uid)
    return zone is None or zone.show


def shown_regions(sheet: TurkeyTrimSheet) -> tuple[list[int], list[Rect]]:
    """Indices and rects of the regions that can be seen and clicked."""
    indices, rects = [], []
    for index, region in enumerate(sheet.regions):
        if region_shown(sheet, region):
            indices.append(index)
            rects.append(region_rect(region))
    return indices, rects


def hidden_zone_uids(sheet: TurkeyTrimSheet) -> set[int]:
    return {zone.uid for zone in sheet.zones if not zone.show}


def image_size(sheet: TurkeyTrimSheet) -> tuple[int, int]:
    """The sheet's pixel grid. (0, 0) when there is no image or its file is missing."""
    image = sheet.image
    if image is None:
        return (0, 0)
    width, height = image.size
    return (width, height)


def region_rect(region: TurkeyTrimRegion) -> Rect:
    return Rect(region.uv_min[0], region.uv_min[1], region.uv_max[0], region.uv_max[1])


def region_tile_axis(region: TurkeyTrimRegion) -> TileAxis:
    return TileAxis[region.tile_axis]


def uses_image(material: bpy.types.Material, image: bpy.types.Image) -> bool:
    """True when an Image Texture node in the material, or in a node group it uses,
    shows this image: the sheet's normal or roughness map, for example."""
    tree = material.node_tree
    seen: set[str] = set()
    stack = [tree] if tree is not None else []
    while stack:
        tree = stack.pop()
        for node in tree.nodes:
            if node.bl_idname == "ShaderNodeTexImage" and node.image == image:
                return True
            group = getattr(node, "node_tree", None)
            if group is not None and group.name not in seen:
                seen.add(group.name)
                stack.append(group)
    return False


def find_sheet_image(material: bpy.types.Material) -> bpy.types.Image | None:
    """Guess the sheet texture: the Image Texture linked to a Base Color input, else the
    first Image Texture node that has an image."""
    tree = material.node_tree
    if tree is None:
        return None
    for link in tree.links:
        node = link.from_node
        if (
            link.to_socket.identifier == "Base Color"
            and node.bl_idname == "ShaderNodeTexImage"
            and node.image is not None
        ):
            return node.image
    for node in tree.nodes:
        if node.bl_idname == "ShaderNodeTexImage" and node.image is not None:
            return node.image
    return None
