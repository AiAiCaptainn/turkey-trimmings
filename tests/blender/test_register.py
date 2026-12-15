# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""register() and unregister() must mirror each other exactly (AGENTS.md section 4.2)."""

import unittest
from collections import Counter

import bpy

from .extension_loader import load_extension

# Types the extension may attach properties to. Extend this as the data model grows.
_WATCHED_TYPES = (
    bpy.types.Material,
    bpy.types.Image,
    bpy.types.Mesh,
    bpy.types.Object,
    bpy.types.Scene,
    bpy.types.WindowManager,
)


def _snapshot() -> dict[str, frozenset[str]]:
    snapshot = {t.__name__: frozenset(dir(t)) for t in _WATCHED_TYPES}
    snapshot["bpy.types"] = frozenset(dir(bpy.types))
    for name in ("save_pre", "save_post", "load_pre", "load_post", "depsgraph_update_post"):
        # Count copies: a leaked handler added again has the same id as the first one.
        counts = Counter(map(id, getattr(bpy.app.handlers, name)))
        snapshot[f"handlers.{name}"] = frozenset(counts.items())
    for menu in ("VIEW3D_MT_uv_map", "IMAGE_MT_uvs"):
        draw = getattr(bpy.types, menu).draw
        funcs = getattr(draw, "_draw_funcs", [draw])
        snapshot[f"menu.{menu}"] = frozenset(Counter(map(id, funcs)).items())
    return snapshot


class TestRegister(unittest.TestCase):
    def setUp(self) -> None:
        self.ext = load_extension()

    def test_register_unregister_cycle_leaves_nothing_behind(self) -> None:
        before = _snapshot()
        for cycle in range(2):
            self.ext.register()
            self.ext.unregister()
            after = _snapshot()
            for key, names in before.items():
                with self.subTest(cycle=cycle, scope=key):
                    self.assertEqual(sorted(after[key] - names), [])
                    self.assertEqual(sorted(names - after[key]), [])

    def test_no_draw_handlers_left_after_unregister(self) -> None:
        self.ext.register()
        self.ext.unregister()
        self.assertEqual(self.ext.draw._handlers, [])

    def test_no_turkey_classes_left_after_unregister(self) -> None:
        self.ext.register()
        self.ext.unregister()
        leftovers = [name for name in dir(bpy.types) if name.startswith("TURKEY_")]
        self.assertEqual(leftovers, [])