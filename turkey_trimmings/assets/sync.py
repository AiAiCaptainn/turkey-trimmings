# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Keep a trim material's asset metadata in step with its trim sheet.

Called explicitly from operators and before every save. Never from a draw callback
(AGENTS.md section 4.5).
"""

import bpy

from ..core.asset_summary import (
    SUMMARY_KEY,
    build_summary,
    managed_tags,
    split_list,
    tag_changes,
)


def _previous_tags(asset_data) -> list[str]:
    summary = asset_data.get(SUMMARY_KEY)
    if summary is None:
        return []
    return split_list(str(summary.get("tags", "")))


def _apply_tags(asset_data, previous: list[str], wanted: list[str]) -> None:
    current = [tag.name for tag in asset_data.tags]
    to_add, to_remove = tag_changes(previous, wanted, current)
    for name in to_remove:
        asset_data.tags.remove(asset_data.tags[name])
    for name in to_add:
        asset_data.tags.new(name, skip_if_exists=True)


def sync_material(material: bpy.types.Material) -> bool:
    """Update the summary and tags of one material. Returns whether anything was done.

    Linked materials are skipped: their metadata belongs to the library file.
    """
    asset_data = material.asset_data
    if asset_data is None or material.library is not None:
        return False

    sheet = material.turkey_trim
    previous = _previous_tags(asset_data)
    if not sheet.is_trim_sheet:
        if SUMMARY_KEY not in asset_data:
            return False
        _apply_tags(asset_data, previous, [])
        del asset_data[SUMMARY_KEY]
        return True

    zone_names = [zone.name for zone in sheet.zones]
    wanted = managed_tags(zone_names)
    _apply_tags(asset_data, previous, wanted)
    asset_data[SUMMARY_KEY] = build_summary(
        sheet.data_version,
        len(sheet.regions),
        zone_names,
        tuple(sheet.physical_size),
        wanted,
    )
    return True


def sync_all(data: bpy.types.BlendData) -> int:
    """Sync every local material asset. Returns how many were updated."""
    return sum(sync_material(material) for material in data.materials)
