# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Default shortcuts. They go in the add-on key configuration, so they show under
Preferences > Keymap and users can change or turn them off."""

import bpy

# (keymap name, space type, operator idname, key, modifiers). Alt+T is unused in
# Mesh Edit Mode in Blender 5.3's default keymap.
SHORTCUTS = (("Mesh", "EMPTY", "turkey.pick_region", "T", {"alt": True}),)

# (keymap, keymap item) pairs added in register(), removed in unregister(). Holding
# these is the standard pattern for add-on keymaps: they belong to the window manager,
# which outlives undo steps and file loads, unlike data in bpy.data.
_items: list[tuple[object, object]] = []


def register() -> None:
    # Reading the window manager's key configurations is the one use of bpy.context
    # allowed in register(): Blender has no other way to add add-on shortcuts.
    keyconfig = bpy.context.window_manager.keyconfigs.addon
    if keyconfig is None:
        return
    for km_name, space_type, idname, key, modifiers in SHORTCUTS:
        keymap = keyconfig.keymaps.new(name=km_name, space_type=space_type)
        item = keymap.keymap_items.new(idname, key, "PRESS", **modifiers)
        _items.append((keymap, item))


def unregister() -> None:
    while _items:
        keymap, item = _items.pop()
        keymap.keymap_items.remove(item)
