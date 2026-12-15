# Setting up a trim sheet asset library

This guide turns loose trim sheet textures into Blender assets that carry their trim
definitions. Once set up, you drag a trim material from the Asset Browser onto an object,
and its regions are ready to use straight away.

## 1. Create the library folder

Pick one folder for all your trims, for example:

```
Trims/
  blender_assets.cats.txt      (created by Blender when you add catalogs)
  iron_alu/
    iron_alu.blend
    textures/
      iron_alu_albedo.png
      iron_alu_normal.png
      iron_alu_orm.png
  building_details/
    building_details.blend
    textures/
      ...
```

Use **one .blend per trim sheet**, with its textures next to it. That keeps each sheet
self-contained and easy to update.

Then register the folder in Blender: **Edit → Preferences → File Paths → Asset
Libraries → +**, and pick the `Trims` folder.

## 2. Build one trim material

1. Open (or create) the sheet's .blend inside its folder, e.g. `iron_alu/iron_alu.blend`.
2. Make the material as usual, with the sheet's textures in Image Texture nodes.
3. In **Material Properties → Trim Sheet**, press **Create trim sheet**. The texture
   feeding Base Color is picked up automatically.
4. Set the physical size, then add zones and regions. The UV editor overlay helps
   here.
5. **Make texture paths relative**: **File → External Data → Make Paths Relative**. If a
   texture path is absolute, the Asset section of the Trim Sheet panel warns you.
   Absolute paths break as soon as the library moves to another folder or machine.

## 3. Mark it as an asset

In the Trim Sheet panel, open **Asset** and press **Mark as trim asset**. This:

- marks the material as an asset and generates its preview;
- writes a short description (you can replace it, and it won't be overwritten);
- adds the tag `trim sheet` and one tag per zone, so typing `iron` or `trim` in the
  Asset Browser's search finds it;
- stores a small summary of the sheet (region count, zones, physical size) in the
  asset metadata.

Tags you add yourself are never touched. The add-on only removes tags it added, e.g.
when you rename a zone.

The summary and tags are refreshed **every time you save**, or on demand with **Update
asset metadata**.

Assign a **catalog** in the Asset Browser (e.g. *Trims/Metal*, *Trims/Building*) to keep
the library organised.

Save the file.

## 4. Choose how the trim is imported

Under **Asset → Import method** you can set a preferred method for this trim:

| Method | When to use it |
|---|---|
| **Link** | Editing the master trim file updates every scene that uses it. Best for a shared trim library. The trim is read-only in the scenes that use it: edit regions in the library file. |
| **Append (Reuse Data)** | An independent copy, appended once per file and reused after that. Good when a scene needs its own tweaks. |
| **Append** | A new independent copy every time. |

Left unset, Blender uses the Asset Browser's own import setting.

Either way the trim definition comes along: a linked material keeps its sheet and
metadata, and an appended material keeps its sheet (Blender removes the asset metadata
from appended copies, which is expected).

## 5. Use it

1. Open the Asset Browser, pick your library, and drag the trim material onto an
   object (or add it to a material slot).
2. Make it the active material slot, enter Edit Mode, select faces, and click a region
   with the **Apply Trim** tool in the UV editor.

## Updating a sheet

Open the sheet's own .blend, edit regions or zones, and save. Linked users get the
change the next time their file is opened or reloaded. Appended copies keep the old
definition until they are appended again.
