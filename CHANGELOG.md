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