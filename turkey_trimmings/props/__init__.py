# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Property groups: the persistent trim sheet data model.

Everything stored here is a file format. See AGENTS.md section 4.4 before changing it.
"""

import bpy

from .types import (
    DATA_VERSION,
    REGION_STORED_FIELDS,
    SHEET_STORED_FIELDS,
    TILE_AXIS_ITEMS,
    ZONE_STORED_FIELDS,
    TurkeyTrimRegion,
    TurkeyTrimSheet,
    TurkeyTrimZone,
    classes,
)

__all__ = (
    "DATA_VERSION",
    "REGION_STORED_FIELDS",
    "SHEET_STORED_FIELDS",
    "TILE_AXIS_ITEMS",
    "ZONE_STORED_FIELDS",
    "TurkeyTrimRegion",
    "TurkeyTrimSheet",
    "TurkeyTrimZone",
)

_register_classes, _unregister_classes = bpy.utils.register_classes_factory(classes)


def register() -> None:
    _register_classes()
    bpy.types.Material.turkey_trim = bpy.props.PointerProperty(type=TurkeyTrimSheet)


def unregister() -> None:
    del bpy.types.Material.turkey_trim
    _unregister_classes()
