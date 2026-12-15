# Turkey Trimmings

A Blender extension for working with trim sheets.

> **Status: early development.** Nothing user-facing is implemented yet.

## Planned features

- **Trim sheet definitions stored in materials**: regions, zones (for sheets that mix
  materials, such as brushed iron and anodized aluminium), tiling and rotation rules, and
  physical size.
- **Paint by numbers**: select faces, click a region, and the UVs are fitted to it.
- **Hotspotting**: UV islands are matched to suitable regions automatically.
- **UV editor overlay** for authoring and picking regions.
- **Asset Browser integration**: trim materials carry searchable metadata.

## Guides

- [Setting up a trim sheet asset library](docs/asset-library.md)

## Requirements

Blender 5.3 or newer.

## Development

See [AGENTS.md](AGENTS.md) for the project rules, layout and conventions.

Run the tests headless:

```sh
blender -b --factory-startup --python-exit-code 1 --python scripts/run_tests.py
```

Build the extension zip:

```sh
blender --command extension build --source-dir turkey_trimmings --output-dir dist
```

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).