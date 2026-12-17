# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-17

Tested with Blender 5.3.1 on Windows 11.

### Added
- Project scaffold: extension manifest, package layout, headless test runner.
- A quick start guide (docs/quick-start.md), and GIFs of the main tools in the README.
- Trim sheet data model (data version 1), stored on materials: zones, regions, tiling
  axis, rotation/flip/hotspot flags, physical size and padding.
- "Trim Sheet" panel in Material Properties and in the UV editor sidebar (Trim tab):
  create a sheet (detects the texture from the material's nodes), edit zones and
  regions, and see warnings for invalid regions and strips that can't tile.
- UV / image editor overlay: draws the active material's trim regions over the sheet
  image (or an empty UV editor), filled with their zone color. The active region is
  outlined in white, problem regions in red, and names are shown where they fit. Toggles
  for regions, labels and fill opacity are under Overlays → Trim Sheet.
- Click-to-apply: the **Apply Trim** tool in the UV editor toolbar fits the selected
  faces into the region you click. There is also an "Apply to selected faces" button on
  the active region. Each UV island is straightened, rotated 90° if that fits better and
  the region allows it, and un-mirrored unless flipping is allowed. It is then stretched
  to fill the region, or for tiling strips, fitted across the strip and scaled evenly
  along it. Faces without UVs are unwrapped first. Sheet padding is respected, and the
  faces are assigned the trim sheet's material (optional).
- Asset library support: **Mark as trim asset** marks the material as an asset with a
  preview, a description, a `trim sheet` tag and one tag per zone, plus a summary in the
  asset metadata. Tags and summary are kept up to date on every save (user-added tags are
  never touched). The Trim Sheet panel can set the asset's preferred import method and
  warns about absolute texture paths. See docs/asset-library.md.
- Automatic hotspotting (**Hotspot selected faces**, in the Trim Sheet panel and the UV
  menus of the 3D Viewport and UV editor): each selected island goes to the region whose
  real-world size and shape match it best, taking object scale into account. Tiling
  strips are matched on their width only. Regions with Hotspot off are never chosen, and
  **Use zones** limits it to the zones you pick. Regions within the **Variation** margin
  of the best match are picked at random (change **Seed** for a different pick). Islands
  are also given a random offset along tiling strips, and a random 180° turn or mirror
  where the region allows it (each can be turned off under Randomize).
- **Split at sharp edges** option for click-to-apply, the Apply Trim tool and
  hotspotting: faces meeting at more than the split angle (default 60°) are fitted as
  separate islands, even when their UVs are connected.
- **Edit Trim Regions** tool in the UV editor and Image Editor toolbars: drag a region
  to move it, drag its edges or corners (shown as handles on the active region) to
  resize it, and drag on empty space or Shift-drag anywhere to draw a new region. Click
  a region to make it active, and press X or Delete to remove it. Edges snap to whole
  sheet pixels, to other regions' edges and to the sheet border; hold Ctrl to snap to a
  coarser grid (16 px by default). Esc or right click cancels a drag.
- 3D viewport trim picker (**Pick trim region**): in Mesh Edit Mode, press Alt+T, use
  the 3D Viewport's UV menu or the button in the sidebar's Trim tab, and the trim sheet
  is shown over the view. The region under the pointer is highlighted and named in the
  header. Click it to fit the selected faces into it, scroll to zoom, and press Esc,
  right click or click outside the sheet to cancel. The shortcut can be changed in
  Preferences → Keymap. The Trim tab also has large buttons to pick and to apply the
  active region, and a hotspot button for each trim material on the object and each of
  its zones.
- Zone filters: an eye toggle on each zone in the zone list. A hidden zone's regions are
  not drawn or clickable in the UV editor overlay, the Apply Trim and Edit Trim Regions
  tools, or the 3D viewport picker, and are greyed out in the region list. Hotspotting
  skips hidden zones by default (change it under Use zones). The setting is saved
  with the material. Regions without a zone are always shown.
- **Duplicate region** (button in the region list, or Shift+D with the Edit Trim Regions
  tool): copies the active region and places the copy right beside it, on the sheet and
  clear of other regions where there is room.
- The UV editor's Trim tab has buttons to switch to the Apply Trim and Edit Trim Regions
  tools.
- The Trim Sheet panel says which asset library the file is in, or how to set one up.
- **New regions** zone choice (above the region list): the zone new regions are added to,
  saved with the sheet. It defaults to no zone. Duplicated regions keep the original's
  zone.

### Changed
- The Apply Trim tool now ignores clicks that miss every region. Before, they reached
  the UV editor's own select, which deselected all faces.
- New regions no longer join the zone highlighted in the zone list, which made it
  impossible to add a region without a zone once a zone existed.
- The region list shows "Tiles U", "Tiles V" and "No hotspot" as text instead of icons.
- The overlay is now also drawn over any other image the material uses (for example the
  normal map), not only the sheet image.

### Fixed
- Island shape is now measured from the mesh's real edge lengths instead of its current
  UVs. Before, an island already stretched by an earlier fit could be rotated the wrong
  way (short side along the long side of the region), and changing the hotspot seed
  had no effect after the first run.
- Faces with broken UVs are now unwrapped before fitting: UVs collapsed to a line (as
  extruding gives the new side faces), turned over compared with the rest of their
  island (as an extrude's bottom cap is), or crossing over themselves. Before, they
  were fitted as they were and came out warped. Faces with usable UVs keep them.
- Linked trim materials: the Trim Sheet panel's apply and hotspot buttons were greyed
  out along with the sheet's settings, though they only change the mesh. They now
  work, and the panel says how to pick another region.

[Unreleased]: https://github.com/AiAiCaptainn/turkey-trimmings/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/AiAiCaptainn/turkey-trimmings/releases/tag/v0.1.0
