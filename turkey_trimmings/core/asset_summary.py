# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""The asset metadata summary of a trim sheet. Pure Python, no bpy.

The summary lives in ``material.asset_data["turkey_trim"]`` and holds plain values only
(asset metadata refuses ID pointers). See docs/data-model.md, "Asset metadata summary".
"""

import ntpath
import posixpath

SUMMARY_KEY = "turkey_trim"
TRIM_TAG = "trim sheet"
LIST_SEPARATOR = ";"


def clean_name(name: str) -> str:
    """A zone name safe to store in a ';'-separated list."""
    return name.replace(LIST_SEPARATOR, ",").strip()


def join_list(items: list[str]) -> str:
    return LIST_SEPARATOR.join(items)


def split_list(text: str) -> list[str]:
    return [item for item in text.split(LIST_SEPARATOR) if item]


def managed_tags(zone_names: list[str]) -> list[str]:
    """The tags this add-on maintains: the trim tag plus each distinct zone name."""
    tags = [TRIM_TAG]
    for name in zone_names:
        name = clean_name(name)
        if name and name not in tags:
            tags.append(name)
    return tags


def tag_changes(
    previous: list[str], wanted: list[str], current: list[str]
) -> tuple[list[str], list[str]]:
    """(tags to add, tags to remove). Only tags this add-on added before are removed, so
    tags the user added by hand are never touched."""
    to_add = [tag for tag in wanted if tag not in current]
    to_remove = [tag for tag in previous if tag not in wanted and tag in current]
    return to_add, to_remove


def build_summary(
    data_version: int,
    region_count: int,
    zone_names: list[str],
    physical_size: tuple[float, float],
    tags: list[str],
) -> dict:
    return {
        "data_version": data_version,
        "region_count": region_count,
        "zones": join_list([n for n in (clean_name(z) for z in zone_names) if n]),
        "physical_size": [float(physical_size[0]), float(physical_size[1])],
        # Which tags we added, so later syncs can remove them without touching the user's.
        "tags": join_list(tags),
    }


def default_description(region_count: int, zone_names: list[str]) -> str:
    noun = "region" if region_count == 1 else "regions"
    text = f"Trim sheet with {region_count} {noun}"
    names = [n for n in (clean_name(z) for z in zone_names) if n]
    if names:
        text += ": " + ", ".join(names)
    return text


def is_relative_path(filepath: str, packed: bool) -> bool:
    """Whether a texture travels with its .blend: packed, or a '//' relative path."""
    return packed or not filepath or filepath.startswith("//")


def _normalized(path: str) -> str:
    # Library paths and file paths may mix separators and case on Windows; compare in a
    # form that ignores both. On other systems this only tidies the separators.
    if "\\" in path or (len(path) > 1 and path[1] == ":"):
        return ntpath.normcase(ntpath.normpath(path))
    return posixpath.normpath(path)


def library_containing(file_path: str, libraries: list[tuple[str, str]]) -> str | None:
    """Name of the asset library (name, folder) whose folder holds ``file_path``, or None.
    An unsaved file (empty path) is in no library."""
    if not file_path:
        return None
    path = _normalized(file_path)
    for name, folder in libraries:
        if not folder:
            continue
        root = _normalized(folder).rstrip("\\/")
        if path.startswith(root + ("\\" if "\\" in path else "/")):
            return name
    return None
