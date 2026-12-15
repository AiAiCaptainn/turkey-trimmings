# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Pure-Python logic: fitting, scoring and geometry.

Nothing in this package may import bpy, bmesh, gpu, blf or mathutils, so it can
be unit tested with plain Python. tests/unit/test_layout.py enforces this.
"""