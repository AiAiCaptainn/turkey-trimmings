# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

import unittest

from core.asset_summary import (
    TRIM_TAG,
    build_summary,
    clean_name,
    default_description,
    is_relative_path,
    library_containing,
    managed_tags,
    split_list,
    tag_changes,
)


class TestTags(unittest.TestCase):
    def test_trim_tag_first_then_zones(self) -> None:
        self.assertEqual(
            managed_tags(["Brushed iron", "Anodized aluminium"]),
            [TRIM_TAG, "Brushed iron", "Anodized aluminium"],
        )

    def test_duplicates_and_blanks_dropped(self) -> None:
        self.assertEqual(managed_tags(["Iron", " Iron ", "", "  "]), [TRIM_TAG, "Iron"])

    def test_changes_add_missing(self) -> None:
        self.assertEqual(tag_changes([], [TRIM_TAG, "Iron"], ["mine"]), ([TRIM_TAG, "Iron"], []))

    def test_changes_remove_only_our_stale_tags(self) -> None:
        add, remove = tag_changes(
            previous=[TRIM_TAG, "Iron"],
            wanted=[TRIM_TAG, "Steel"],
            current=[TRIM_TAG, "Iron", "mine"],
        )
        self.assertEqual(add, ["Steel"])
        self.assertEqual(remove, ["Iron"])

    def test_user_tag_with_zone_name_kept_if_never_ours(self) -> None:
        _add, remove = tag_changes(previous=[TRIM_TAG], wanted=[TRIM_TAG], current=["Iron"])
        self.assertEqual(remove, [])


class TestSummary(unittest.TestCase):
    def test_plain_values_only(self) -> None:
        summary = build_summary(1, 3, ["Iron", "Alu;minium"], (2.0, 1.0), [TRIM_TAG, "Iron"])
        self.assertEqual(
            summary,
            {
                "data_version": 1,
                "region_count": 3,
                "zones": "Iron;Alu,minium",
                "physical_size": [2.0, 1.0],
                "tags": "trim sheet;Iron",
            },
        )

    def test_split_round_trip(self) -> None:
        self.assertEqual(split_list("a;b;;c"), ["a", "b", "c"])
        self.assertEqual(split_list(""), [])

    def test_clean_name(self) -> None:
        self.assertEqual(clean_name(" a;b "), "a,b")


class TestDescription(unittest.TestCase):
    def test_with_zones(self) -> None:
        self.assertEqual(
            default_description(12, ["Iron", "Alu"]), "Trim sheet with 12 regions: Iron, Alu"
        )

    def test_singular_without_zones(self) -> None:
        self.assertEqual(default_description(1, []), "Trim sheet with 1 region")


class TestRelativePath(unittest.TestCase):
    def test_relative(self) -> None:
        self.assertTrue(is_relative_path("//textures/iron.png", False))

    def test_absolute(self) -> None:
        self.assertFalse(is_relative_path("C:/textures/iron.png", False))

    def test_packed_or_generated(self) -> None:
        self.assertTrue(is_relative_path("C:/textures/iron.png", True))
        self.assertTrue(is_relative_path("", False))


class TestLibraryContaining(unittest.TestCase):
    LIBS = [("Trims", "D:\\Assets\\Trims"), ("Other", "D:\\Assets\\Other\\")]

    def test_file_in_library(self) -> None:
        self.assertEqual(library_containing("D:\\Assets\\Trims\\metal.blend", self.LIBS), "Trims")

    def test_subfolder_case_and_separators(self) -> None:
        self.assertEqual(library_containing("d:/assets/other/sub/x.blend", self.LIBS), "Other")

    def test_not_in_any(self) -> None:
        self.assertIsNone(library_containing("D:\\Assets\\Trimsheets\\x.blend", self.LIBS))
        self.assertIsNone(library_containing("", self.LIBS))
        self.assertIsNone(library_containing("D:\\x.blend", [("Empty", "")]))

    def test_posix_paths(self) -> None:
        libs = [("Home", "/home/me/assets")]
        self.assertEqual(library_containing("/home/me/assets/a.blend", libs), "Home")
        self.assertIsNone(library_containing("/home/me/assets2/a.blend", libs))
