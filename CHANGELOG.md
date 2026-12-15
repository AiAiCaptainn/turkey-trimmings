# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Project scaffold: extension manifest, package layout, headless test runner.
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