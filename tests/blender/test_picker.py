# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""The 3D viewport trim picker: its shortcut, menu entry, panel and helpers.

The modal picker needs a window and mouse events, so it is checked in the GUI with
simulated events rather than here.
"""

import bmesh
import bpy

from .test_sheet import SheetTestCase


def _shortcuts(kc) -> list:
    if "Mesh" not in kc.keymaps:
        return []
    return [
        (i.type, i.alt, i.ctrl, i.shift)
        for i in kc.keymaps["Mesh"].keymap_items
        if i.idname == "turkey.pick_region"
    ]


class TestPickerRegistration(SheetTestCase):
    def test_alt_t_in_mesh_edit_mode(self) -> None:
        kc = bpy.context.window_manager.keyconfigs.addon
        self.assertEqual(_shortcuts(kc), [("T", True, False, False)])

    def test_shortcut_removed_and_not_duplicated(self) -> None:
        kc = bpy.context.window_manager.keyconfigs.addon
        self.ext.unregister()
        self.assertEqual(_shortcuts(kc), [])
        self.ext.register()
        self.assertEqual(len(_shortcuts(kc)), 1)

    def test_alt_t_free_in_default_mesh_keymap(self) -> None:
        kc = bpy.context.window_manager.keyconfigs.default
        taken = [
            i.idname
            for i in kc.keymaps["Mesh"].keymap_items
            if i.type == "T" and i.alt and not (i.ctrl or i.shift or i.oskey)
        ]
        self.assertEqual(taken, [])

    def test_sidebar_panel_registered(self) -> None:
        panel = bpy.types.TURKEY_PT_view3d_trim
        self.assertEqual((panel.bl_space_type, panel.bl_category), ("VIEW_3D", "Trim"))

    def test_needs_a_3d_viewport(self) -> None:
        self.create_sheet()
        self.assertFalse(bpy.ops.turkey.pick_region.poll())


class TestPickerHelpers(SheetTestCase):
    def test_has_selected_faces(self) -> None:
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=2, y_segments=1, size=1.0)
        bm.to_mesh(self.obj.data)
        bm.free()
        bpy.ops.object.mode_set(mode="EDIT")
        try:
            has_selected = self.ext.ops.picker.has_selected_faces
            bm = bmesh.from_edit_mesh(self.obj.data)
            for face in bm.faces:
                face.select_set(False)
            self.assertFalse(has_selected(self.obj))
            bm.faces.ensure_lookup_table()
            bm.faces[0].select_set(True)
            self.assertTrue(has_selected(self.obj))
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")

    def test_draw_state_closes_on_unregister(self) -> None:
        picker = self.ext.draw.picker
        picker.update(None, 3)
        picker._state["region"] = 1234
        self.assertTrue(picker.is_open())
        self.ext.unregister()
        self.assertFalse(picker.is_open())
        self.ext.register()
