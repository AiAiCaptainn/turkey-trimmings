# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Load the extension the way Blender's extension system does.

Installed extensions are imported as ``bl_ext.<repo>.<id>``. Loading the package
under a fake repository module keeps tests honest: an absolute import of
``turkey_trimmings`` inside the package fails here, just as it would for users.
"""

import importlib
import sys
import types
from pathlib import Path
from types import ModuleType

import bl_ext  # noqa: F401  (Blender creates this namespace at startup)

REPO_ROOT = Path(__file__).resolve().parents[2]
REPO_MODULE = "bl_ext.turkey_tests"
PACKAGE_MODULE = f"{REPO_MODULE}.turkey_trimmings"


def load_extension() -> ModuleType:
    if PACKAGE_MODULE in sys.modules:
        return sys.modules[PACKAGE_MODULE]
    if REPO_MODULE not in sys.modules:
        repo = types.ModuleType(REPO_MODULE)
        repo.__path__ = [str(REPO_ROOT)]
        sys.modules[REPO_MODULE] = repo
    return importlib.import_module(PACKAGE_MODULE)