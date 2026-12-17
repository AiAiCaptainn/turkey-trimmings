# Quick start

From a trim sheet texture to a textured model in a few minutes. You need Blender 5.3 or
newer and a trim sheet texture: one image with several strips and panels on it.

## 1. Install

Download `turkey_trimmings-<version>.zip` from the Releases page. In Blender, open
**Edit → Preferences → Get Extensions**, click the arrow at the top right and choose
**Install from Disk...**, then pick the zip. (Dragging the zip into Blender works too.)

## 2. Make the trim sheet

1. Make a material for the sheet and connect your texture: an **Image Texture** node
   into the Principled BSDF's **Base Color**.
2. In **Material Properties**, open the **Trim Sheet** panel and click **Create trim
   sheet**. It finds the texture from the material's nodes. Its pixel size is the
   sheet's grid.
3. Set **Width** and **Height** to the real-world size the whole sheet covers, in
   metres. Hotspotting uses this to match islands to regions of the right size.

### Zones (optional)

If one sheet mixes surfaces, such as painted iron on the left and anodized aluminium on
the right, add a zone for each under **Zones** and name them. Each zone has its own
colour in the overlay, and hotspotting can be limited to some zones. A sheet of loose
details doesn't need any.

## 3. Lay out the regions

![Drawing and duplicating regions with the Edit Trim Regions tool](images/regions.gif)

1. Open a **UV Editor** and show the sheet's texture in it.
2. Open the sidebar (**N**) and its **Trim** tab, then click **Edit Regions** (or pick
   **Edit Trim Regions** in the toolbar).
3. Drag on an empty part of the sheet to draw a region. Edges snap to whole pixels, to
   other regions' edges and to the sheet border; hold **Ctrl** to snap to a coarser
   grid. Shift-drag draws a new region even on top of another one.
4. Drag a region to move it, or drag its edges and corners to resize it. **Esc** or a
   right click cancels a drag.
5. **Shift+D** duplicates the active region and puts the copy right beside it: handy for
   rows of panels the same size. **X** or **Delete** removes it.

In the region details under the list:

- **Name** it, and choose its **Zone**. **New regions** above the list picks the zone
  that new regions go in.
- **Tiling**: set **U** or **V** for a strip that repeats along its length (it must run
  the full width or height of the sheet). UVs may then run past the region and wrap.
- **Rotation** and **Flip**: whether an island may be turned 90° or mirrored to fit.
  Turn **Flip** off for anything with text or directional lighting.
- **Hotspot**: off for one-off details you only ever want to pick by hand.

## 4. Apply trims by hand

Select faces in Edit Mode, then any of these:

- **3D viewport: Alt+T** shows the sheet over the view. Hover to see each region's
  name, click one to apply it. Esc or a click outside the sheet cancels. It's also in
  the 3D viewport's **UV** menu and the sidebar's **Trim** tab.
- **UV editor: Apply Trim tool.** Click a region on the sheet.
- **Apply to selected faces** in the region details applies the active region.

![Picking trim regions in the 3D viewport with Alt+T](images/picker.gif)

Each UV island is straightened, turned to suit the region and fitted to it. Faces that
have no usable UVs (never unwrapped, or squashed flat by an extrude) are unwrapped
first. The faces also get the sheet's material, unless you turn off **Assign
material** in the operator's panel at the bottom left.

## 5. Hotspot

Select faces and click **Hotspot selected faces**, in the **Trim** tab of the 3D
viewport's sidebar or the UV menus. The Trim tab also has a button for each zone of each
trim material on the object, to hotspot with that zone only.

Each island goes to the region whose real size and shape fit it best. In the
operator's panel at the bottom left you can change:

- **Variation**: regions within this margin of the best match are picked at random.
  Change **Seed** for a different pick.
- **Randomize**: offset along strips, and random 180° turns and mirrors where the region
  allows them.
- **Use zones**: which zones to pick from.
- **Split at sharp edges**: treat faces meeting at more than the angle as separate
  islands, even when their UVs are connected. Useful on boxy shapes.

## Tips

- The face selection highlight can hide the result. Turn it down under **Overlays →
  Mesh Edit Mode → Faces**, or change the face select colour's alpha in the theme.
- The **Alt+T** shortcut can be changed in **Preferences → Keymap** (search for "Pick
  trim region").
- The eye icon next to a zone hides its regions in the overlays and pickers, and
  hotspotting skips it by default.

## Next

To keep your trim sheets in one place and drag them onto any model, see
[Setting up a trim sheet asset library](asset-library.md).
