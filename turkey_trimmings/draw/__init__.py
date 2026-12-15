# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Overlay drawing (gpu / blf) and the draw handler lifecycle.

Every handler added here is stored in _handlers and removed in unregister().
"""

# (space type, handle, region type) for each installed draw handler.
_handlers: list[tuple[type, object, str]] = []


def register() -> None:
    pass


def unregister() -> None:
    while _handlers:
        space, handle, region_type = _handlers.pop()
        space.draw_handler_remove(handle, region_type)