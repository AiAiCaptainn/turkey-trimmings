# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Helpers that sync a trim sheet summary into material asset metadata."""

import bpy

from .sync import sync_all, sync_material

__all__ = ("sync_all", "sync_material")


@bpy.app.handlers.persistent
def _sync_before_save(*_args) -> None:
    sync_all(bpy.data)


def register() -> None:
    bpy.app.handlers.save_pre.append(_sync_before_save)


def unregister() -> None:
    if _sync_before_save in bpy.app.handlers.save_pre:
        bpy.app.handlers.save_pre.remove(_sync_before_save)
