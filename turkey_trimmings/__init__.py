# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Turkey Trimmings: trim sheet tools for Blender.

This module only registers the subpackages. Keep logic out of it.
"""

from . import assets, draw, ops, props, tools, ui

# Registration order matters: properties first (others may reference them),
# drawing last. Unregistration runs in reverse.
_modules = (props, assets, ops, ui, tools, draw)


def register() -> None:
    for module in _modules:
        module.register()


def unregister() -> None:
    for module in reversed(_modules):
        module.unregister()
