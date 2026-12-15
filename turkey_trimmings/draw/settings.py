# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Overlay display settings.

Stored on the WindowManager: session UI state, not part of a trim sheet, so not part
of the file format.
"""

import bpy
from bpy.props import BoolProperty, FloatProperty

from ..props.updates import on_change


class TurkeyOverlaySettings(bpy.types.PropertyGroup):
    show_regions: BoolProperty(
        name="Trim regions",
        description="Draw the active trim sheet's regions over the image editor",
        default=True,
        update=on_change,
    )
    show_labels: BoolProperty(
        name="Labels",
        description="Draw region names where they fit",
        default=True,
        update=on_change,
    )
    fill_opacity: FloatProperty(
        name="Fill opacity",
        description="Opacity of the zone color filling each region",
        subtype="FACTOR",
        min=0.0,
        max=1.0,
        default=0.15,
        update=on_change,
    )
