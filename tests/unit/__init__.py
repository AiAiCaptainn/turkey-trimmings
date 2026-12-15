# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Tests that run with plain Python. Do not import bpy here.

The package's own __init__ imports bpy, so unit tests import ``core`` directly
(``from core.regions import ...``) with the package folder on sys.path.
"""

import sys
from pathlib import Path

_PACKAGE_DIR = str(Path(__file__).resolve().parents[2] / "turkey_trimmings")
if _PACKAGE_DIR not in sys.path:
    sys.path.insert(0, _PACKAGE_DIR)
