# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Run the test suite.

Inside Blender (all tests):
    blender -b --factory-startup --python-exit-code 1 --python scripts/run_tests.py

With plain Python (unit tests only):
    python scripts/run_tests.py

Extra arguments after ``--`` are passed to unittest as -k name filters, e.g.
    blender -b --factory-startup --python scripts/run_tests.py -- -k register
"""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _in_blender() -> bool:
    try:
        import bpy  # noqa: F401
    except ImportError:
        return False
    return True


def _name_filters(argv: list[str]) -> list[str]:
    # Blender passes its own arguments too; only look at those after "--".
    args = argv[argv.index("--") + 1 :] if "--" in argv else ([] if _in_blender() else argv[1:])
    filters = []
    it = iter(args)
    for arg in it:
        if arg == "-k":
            filters.append(f"*{next(it)}*")
    return filters


def main() -> int:
    sys.path.insert(0, str(REPO_ROOT))
    loader = unittest.TestLoader()
    loader.testNamePatterns = _name_filters(sys.argv) or None

    suites = ["tests/unit"]
    if _in_blender():
        suites.append("tests/blender")
    else:
        print("bpy not available: running unit tests only.")

    suite = unittest.TestSuite()
    for start in suites:
        suite.addTests(loader.discover(str(REPO_ROOT / start), top_level_dir=str(REPO_ROOT)))

    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())