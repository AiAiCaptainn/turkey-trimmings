# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""The persistent trim sheet data model. See docs/data-model.md.

Every attribute name, type and enum number here is a file format. Don't rename,
remove or renumber anything without a migration (AGENTS.md section 4.4).
"""

import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatVectorProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)

from .updates import on_change

# Bump when stored data changes meaning or layout, and add a migration.
DATA_VERSION = 1

# Stored enum: the numbers are permanent. Must match core.regions.TileAxis.
TILE_AXIS_ITEMS = (
    ("NONE", "None", "The trim doesn't repeat", 0),
    ("U", "U", "The trim repeats horizontally. It must span the full sheet width", 1),
    ("V", "V", "The trim repeats vertically. It must span the full sheet height", 2),
)


class TurkeyTrimZone(bpy.types.PropertyGroup):
    """A named surface type on the sheet, such as brushed iron."""

    uid: IntProperty(
        name="UID",
        description="Stable id that regions use to refer to this zone",
        default=0,
        min=0,
    )
    name: StringProperty(
        name="Name",
        description="Zone name, also used as an asset tag",
        default="Zone",
        update=on_change,
    )
    color: FloatVectorProperty(
        name="Color",
        description="Overlay color for this zone's regions",
        subtype="COLOR_GAMMA",
        size=4,
        min=0.0,
        max=1.0,
        default=(0.9, 0.5, 0.2, 1.0),
        update=on_change,
    )
    show: BoolProperty(
        name="Show",
        description="Show this zone's regions on the overlay and in the 3D Viewport picker. "
        "Hotspotting skips hidden zones by default",
        default=True,
        update=on_change,
    )


class TurkeyTrimRegion(bpy.types.PropertyGroup):
    """One trim: a rectangle on the sheet plus how it may be used."""

    uid: IntProperty(
        name="UID",
        description="Stable id of this region",
        default=0,
        min=0,
    )
    name: StringProperty(
        name="Name",
        description="Region name",
        default="Region",
        update=on_change,
    )
    zone_uid: IntProperty(
        name="Zone",
        description="The zone this region belongs to. 0 means no zone",
        default=0,
        min=0,
        update=on_change,
    )
    uv_min: FloatVectorProperty(
        name="Min",
        description="Bottom-left corner in 0-1 UV space",
        size=2,
        min=0.0,
        max=1.0,
        precision=4,
        default=(0.0, 0.0),
        update=on_change,
    )
    uv_max: FloatVectorProperty(
        name="Max",
        description="Top-right corner in 0-1 UV space",
        size=2,
        min=0.0,
        max=1.0,
        precision=4,
        default=(1.0, 1.0),
        update=on_change,
    )
    tile_axis: EnumProperty(
        name="Tiling",
        description="Axis along which the trim repeats past its bounds",
        items=TILE_AXIS_ITEMS,
        default="NONE",
        update=on_change,
    )
    allow_rotate: BoolProperty(
        name="Allow rotation",
        description="Islands may be rotated 90 degrees to fit this region",
        default=True,
    )
    allow_flip: BoolProperty(
        name="Allow flip",
        description="Islands may be mirrored to fit. Mirrors details such as text",
        default=False,
    )
    hotspot: BoolProperty(
        name="Hotspot",
        description="Automatic hotspotting may choose this region. "
        "Turn off for regions that should only be picked by hand",
        default=True,
    )


class TurkeyTrimSheet(bpy.types.PropertyGroup):
    """A trim sheet definition, stored on a material."""

    data_version: IntProperty(
        name="Data version",
        description="Layout version of this data. 0 means never initialised",
        default=0,
        min=0,
    )
    is_trim_sheet: BoolProperty(
        name="Is trim sheet",
        description="This material holds a trim sheet",
        default=False,
    )
    image: PointerProperty(
        name="Image",
        description="The sheet's reference texture. Its size is the pixel grid",
        type=bpy.types.Image,
        update=on_change,
    )
    physical_size: FloatVectorProperty(
        name="Physical size",
        description="Real-world width and height the whole sheet represents",
        size=2,
        unit="LENGTH",
        min=0.001,
        default=(2.0, 2.0),
    )
    padding_px: IntProperty(
        name="Padding",
        description="Inset in pixels when fitting UVs into a region, to avoid bleeding",
        default=0,
        min=0,
        soft_max=64,
        subtype="PIXEL",
    )
    zones: CollectionProperty(type=TurkeyTrimZone)
    regions: CollectionProperty(type=TurkeyTrimRegion)
    next_uid: IntProperty(
        name="Next UID",
        description="Allocator for zone and region ids. Only ever increases",
        default=1,
        min=1,
    )
    new_region_zone_uid: IntProperty(
        name="New regions go in",
        description="Zone that new regions are added to. 0 means no zone",
        default=0,
        min=0,
    )
    active_zone_index: IntProperty(name="Active zone", default=0, min=0)
    active_region_index: IntProperty(
        name="Active region", default=0, min=0, update=on_change
    )


# Fields written explicitly on creation, so a future change of default never alters
# existing data (unset properties read back as the current code's default).
SHEET_STORED_FIELDS = (
    "data_version",
    "is_trim_sheet",
    "physical_size",
    "padding_px",
    "new_region_zone_uid",
)
ZONE_STORED_FIELDS = ("uid", "name", "color", "show")
REGION_STORED_FIELDS = (
    "uid",
    "name",
    "zone_uid",
    "uv_min",
    "uv_max",
    "tile_axis",
    "allow_rotate",
    "allow_flip",
    "hotspot",
)

# Registration order: nested groups before the groups that contain them.
classes = (TurkeyTrimZone, TurkeyTrimRegion, TurkeyTrimSheet)
