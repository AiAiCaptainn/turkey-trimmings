<p align="center">
  <img src="docs/images/icon.png" alt="Turkey Trimmings" width="200">
</p>

# Turkey Trimmings

A Blender extension for working with trim sheets. Lay out the regions of a trim sheet
once, store them in the material, then texture your models by clicking on the sheet or
by letting Turkey Trimmings pick the regions for you.

![Picking trim regions in the 3D viewport with Alt+T](docs/images/picker.gif)

## Features

- **Trim sheets live in the material.** Each material keeps its sheet's regions,
  zones (for sheets that mix surfaces, such as painted iron and anodized aluminium),
  tiling and rotation rules, and real-world size. Everything is saved in the .blend.
- **Click to apply.** Select faces, then click a region with the **Apply Trim** tool in
  the UV editor, or press **Alt+T** in the 3D viewport to pick one from the sheet. Each
  UV island is straightened, turned to match the region and fitted to it. Strips that
  tile are scaled to the right real size along their length.
- **Hotspotting.** Select faces and press **Hotspot selected faces**: every island goes
  to the region that matches its real size and shape best. Limit it to some zones, mix
  near-equal matches for variety, and split islands at sharp edges.
- **Draw regions on the sheet.** The **Edit Trim Regions** tool draws, moves and resizes
  regions in the UV editor, snapping to pixels and to other regions. Shift+D duplicates
  one beside itself.
- **Overlays.** Regions are drawn over the sheet, or any other texture of the material,
  in their zone's colour. Zones can be hidden to declutter.
- **Asset Browser ready.** Mark a trim material as an asset and it carries its trim
  definition with it, plus tags for each zone so the Asset Browser can search them.

![Drawing and duplicating regions with the Edit Trim Regions tool](docs/images/regions.gif)

## Install

1. Download `turkey_trimmings-<version>.zip` from the
   [Releases](../../releases) page. Don't unzip it.
2. In Blender, open **Edit → Preferences → Get Extensions**, click the arrow at the top
   right, and choose **Install from Disk...**. Pick the zip. You can also drag the zip
   into the Blender window.

Each release says which Blender version it was tested with. The minimum is Blender 5.3.

## Guides

- [Quick start](docs/quick-start.md): from a texture to a textured model in a few
  minutes.
- [Setting up a trim sheet asset library](docs/asset-library.md)
- [Data model](docs/data-model.md): how trim sheets are stored, for developers and the
  curious.

## Development

See [AGENTS.md](AGENTS.md) for the project rules, layout and conventions, and
[docs/releasing.md](docs/releasing.md) for how releases are made.

Run the tests headless:

```sh
blender -b --factory-startup --python-exit-code 1 --python scripts/run_tests.py
```

Build the extension zip (the output folder must exist):

```sh
mkdir -p dist
blender --command extension build --source-dir turkey_trimmings --output-dir dist
```

Re-record the GIFs in this README (Blender opens a window and drives it by itself):

```sh
blender --factory-startup --enable-event-simulate --python scripts/record_gifs.py -- picker
blender --factory-startup --enable-event-simulate --python scripts/record_gifs.py -- regions
```

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
