# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Checks that the repository follows the structural rules in AGENTS.md."""

import ast
import re
import tomllib
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = REPO_ROOT / "turkey_trimmings"
CORE_DIR = PACKAGE_DIR / "core"

FORBIDDEN_IN_CORE = {"bpy", "bmesh", "gpu", "gpu_extras", "blf", "mathutils", "bl_ui"}
SPDX_LINE = "# SPDX-License-Identifier: GPL-3.0-or-later"
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def _python_files(*roots: Path) -> list[Path]:
    files: list[Path] = []
    for root in roots:
        files.extend(p for p in root.rglob("*.py") if "__pycache__" not in p.parts)
    return sorted(files)


def _imported_top_level_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module.split(".")[0])
    return modules


class TestCoreIsPurePython(unittest.TestCase):
    def test_core_does_not_import_blender_modules(self) -> None:
        for path in _python_files(CORE_DIR):
            with self.subTest(file=path.relative_to(REPO_ROOT).as_posix()):
                bad = _imported_top_level_modules(path) & FORBIDDEN_IN_CORE
                self.assertEqual(sorted(bad), [])


class TestPackageImports(unittest.TestCase):
    def test_package_uses_relative_imports_only(self) -> None:
        for path in _python_files(PACKAGE_DIR):
            with self.subTest(file=path.relative_to(REPO_ROOT).as_posix()):
                self.assertNotIn("turkey_trimmings", _imported_top_level_modules(path))


class TestSpdxHeaders(unittest.TestCase):
    def test_every_python_file_has_spdx_header(self) -> None:
        roots = (PACKAGE_DIR, REPO_ROOT / "tests", REPO_ROOT / "scripts")
        for path in _python_files(*roots):
            with self.subTest(file=path.relative_to(REPO_ROOT).as_posix()):
                head = path.read_text(encoding="utf-8").splitlines()[:2]
                self.assertIn(SPDX_LINE, head)


class TestManifest(unittest.TestCase):
    def setUp(self) -> None:
        with open(PACKAGE_DIR / "blender_manifest.toml", "rb") as fh:
            self.manifest = tomllib.load(fh)

    def test_id_matches_package_folder(self) -> None:
        self.assertEqual(self.manifest["id"], PACKAGE_DIR.name)

    def test_version_is_semver(self) -> None:
        self.assertRegex(self.manifest["version"], SEMVER)

    def test_license(self) -> None:
        self.assertEqual(self.manifest["license"], ["SPDX:GPL-3.0-or-later"])

    def test_no_bl_info(self) -> None:
        source = (PACKAGE_DIR / "__init__.py").read_text(encoding="utf-8")
        self.assertNotIn("bl_info", source)