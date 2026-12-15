# Trim sheet data model

**Status: implemented, unreleased (data version 1).** Code: `turkey_trimmings/props/`.
Once released, everything in this document is a file format: see AGENTS.md §4.4 before
changing it.

## Overview

```
Material
└── turkey_trim : TurkeyTrimSheet          (PointerProperty)
    ├── zones   : [TurkeyTrimZone]          (CollectionProperty)
    └── regions : [TurkeyTrimRegion]        (CollectionProperty)

Material.asset_data["turkey_trim"]           (summary for search, plain values only)
```

The trim sheet lives on the material that is assigned to the faces. One trim sheet per
material.

## `TurkeyTrimSheet` (on `bpy.types.Material.turkey_trim`)

| Property | Type | Default | Meaning |
|---|---|---|---|
| `data_version` | Int | `0` | Layout version of this data. `0` means "not a trim sheet / never initialised". Written explicitly when a sheet is created (see below). |
| `is_trim_sheet` | Bool | `False` | This material holds a trim sheet. Set by the "Create trim sheet" operator. |
| `image` | Pointer → `Image` | none | The sheet's reference texture. It is drawn in the UV editor overlay and viewport picker, and **its size is the sheet's pixel grid**, so sheets of different resolutions just work. When a sheet is created, this is filled in from the material's node tree (the Image Texture node feeding Base Color, else the first Image Texture node). The user can change it. |
| `physical_size` | Float[2], unit LENGTH | `(2.0, 2.0)` | Real-world width and height the whole sheet represents, in Blender units (metres at unit scale 1). Used for texel density and hotspot size matching. |
| `padding_px` | Int | `0` | Inset in pixels applied when fitting UVs into any region, to avoid bleeding from neighbours. |
| `zones` | Collection → `TurkeyTrimZone` | empty | Surface types on the sheet. Optional: a sheet of loose building details or decals can have none. |
| `regions` | Collection → `TurkeyTrimRegion` | empty | The trims. |
| `next_uid` | Int | `1` | Allocator for zone and region `uid`s. Only ever increases. |
| `new_region_zone_uid` | Int | `0` | Zone `uid` that new regions are added to ("New regions" in the panel). `0` = no zone. Added within data version 1: files saved before it read `0`. |
| `active_zone_index` | Int | `0` | UI list state. |
| `active_region_index` | Int | `0` | UI list state. |

## `TurkeyTrimZone`

A named surface type painted on one texture, e.g. *Brushed iron* and *Anodized
aluminium* on the two halves of a single sheet. Zones are labels for filtering and
display: they don't change which material the faces use.

| Property | Type | Default | Meaning |
|---|---|---|---|
| `uid` | Int | `0` | Stable id, from `next_uid`. Regions refer to zones by this, not by name or index, so renaming and reordering are safe. |
| `name` | String | `"Zone"` | Display name. Also used as an asset tag. |
| `color` | Float[4], COLOR_GAMMA | per zone | Overlay colour for this zone's regions. |
| `show` | Bool | `True` | Zone filter. When off, this zone's regions are not drawn or clickable in the UV editor overlay and the 3D viewport picker, and hotspotting skips them by default. Regions without a zone are always shown. Added within data version 1: files saved before it read the default, so all their zones are shown. |

## `TurkeyTrimRegion`

| Property | Type | Default | Meaning |
|---|---|---|---|
| `uid` | Int | `0` | Stable id, from `next_uid`. |
| `name` | String | `"Region"` | Display name. |
| `zone_uid` | Int | `0` | The zone this region belongs to. `0` = no zone. |
| `uv_min` | Float[2] | `(0.0, 0.0)` | Bottom-left corner, normalised 0–1 UV space. |
| `uv_max` | Float[2] | `(1.0, 1.0)` | Top-right corner, normalised 0–1 UV space. |
| `tile_axis` | Enum | `NONE` | `NONE` = 0, `U` = 1, `V` = 2. The trim repeats along that axis, so UVs may run past its bounds (full-width or full-height strips). Trims never repeat in both directions. |
| `allow_rotate` | Bool | `True` | Island may be rotated 90° to fit. |
| `allow_flip` | Bool | `False` | Island may be mirrored to fit. Off by default because it mirrors details such as text and bevel lighting. |
| `hotspot` | Bool | `True` | Automatic hotspotting may choose this region. When off, the region can only be picked by hand (e.g. unique building components). |

### Invariants
- `0 ≤ uv_min < uv_max ≤ 1` on both axes. Operators enforce this; a zero-size region is
  invalid.
- Regions may overlap. When a click hits several, the smallest one wins.
- A `zone_uid` that matches no zone is treated as `0`, never as an error.
- `tile_axis = U` needs the region to span the whole sheet in U (`uv_min.u = 0`,
  `uv_max.u = 1`, within half a pixel), and likewise for `V`. Only then does UV overflow
  wrap back into the same trim. A strip that stops part-way, like the horizontal bands on
  the right of a strip sheet that also has full-height vertical strips, can't tile by UV
  overflow. The UI flags it, and the fitter treats it as `NONE`.

### Fitting into regions that don't tile
An island is **stretched** to fill a non-tiling region exactly. When there is a choice of
regions (automatic hotspotting, or a group of similar trims), the one closest to the
island's texel density and shape (aspect ratio) is chosen, so the stretch stays as small
as possible. The fitter never cuts geometry.

### Derived values (not stored)
- Pixel grid: `image.size`. If there is no image, or its file is missing (Blender then
  reports `(0, 0)`), pixel features (snapping, pixel readouts) are off and everything
  works in UV units.
- Pixel rectangle: `uv × image.size`.
- Physical size of a region: `uv size × physical_size`.
- Aspect ratio, long axis, and overlay colour (from the zone).

Computing these keeps the stored data free of values that could disagree. It also means
swapping a 1K texture for a 4K one needs no edits.

## Asset metadata summary

Written by one sync function (AGENTS.md §4.5) into `material.asset_data`:

```python
asset_data["turkey_trim"] = {
    "data_version": 1,
    "region_count": 24,
    "zones": "Brushed iron;Anodized aluminium",   # ';'-separated names
    "physical_size": [2.0, 2.0],
    "tags": "trim sheet;Brushed iron;Anodized aluminium",  # tags this add-on added
}
```

Plus tags: `trim sheet` and each zone name, so the Asset Browser's own search finds them.
The `tags` entry records which tags the add-on added, so a later sync (e.g. after a zone
is renamed) removes only those and never a tag the user added. `;` in zone names is
stored as `,`.

The summary is synced when a material is marked with *Mark as trim asset*, by *Update
asset metadata*, and before every save. Linked materials are never synced: their
metadata belongs to the library file. Code: `turkey_trimmings/assets/`,
`turkey_trimmings/core/asset_summary.py`. Setup guide:
[asset-library.md](asset-library.md).

## Storage rules (verified on Blender 5.3.1)

These were checked with a headless script before writing this proposal:

1. **Data survives without the add-on.** A file saved with trim data, then opened and
   re-saved with the add-on disabled, still has all values and the `Image` pointer when
   the add-on is enabled again.
2. **Enums are stored by their number, not their identifier.** Reordering items is safe.
   Changing an item's number silently loses the stored value. So every enum item has an
   explicit, permanent number, and retired numbers are never reused.
3. **Unset properties are not stored.** Reading one returns the *current code's* default.
   This is why `data_version` defaults to `0` and is written explicitly on creation: if it
   defaulted to the current version, an old file that never wrote it would look up to
   date, and its migration would be skipped. For the same reason, the operators that
   create a sheet, zone or region write all their fields explicitly
   (`SHEET_STORED_FIELDS`, `ZONE_STORED_FIELDS`, `REGION_STORED_FIELDS` in
   `props/types.py`), so a later change of default never alters existing data.
4. **Asset metadata refuses ID pointers.** Assigning a data-block raises an error, so the
   summary uses only strings, ints and float arrays.

## Migrations

On `load_post`, for each material with `is_trim_sheet` and `data_version < DATA_VERSION`,
run the migrations in order, then set `data_version = DATA_VERSION`. Linked (library)
materials are read-only. They are migrated in memory where possible, and the user is told
to update the source library file.

## Sample sheets this was checked against

| Sheet | What it needs |
|---|---|
| 1K, half brushed iron panels / half aluminium strips | Two zones on one texture. Full-height strips (`tile_axis = V`) next to non-tiling panels. |
| 2K building details (vents, fan, signs, intercom, plus strips and asphalt) | Many hand-picked, non-rotating regions (`hotspot`, `allow_rotate` off), some text (`allow_flip` off). Full-height strips at the sides. |
| 2K colour strips (vertical full-height, horizontal bands that stop part-way) | `tile_axis = V` on the vertical strips. The horizontal bands can't tile in U (see invariants). |
| 1K ivy decals with alpha | No zones. Bounding-box regions, hand-picked only. |

## Not in version 1

- **Remembering which region each face uses** (a per-face integer attribute holding the
  region `uid`). This would allow "re-fit everything after I moved a region". It is mesh
  data, so it would be a separate format decision.
- **Region tags, variations and weights** for randomised hotspotting.
- **UDIM / multi-tile sheets.**
- **A material per zone** (applying a region also switches the face's material). The
  multi-surface sheets we target are one texture, so zones are labels only. This can be added later
  as a new optional property without a migration.
