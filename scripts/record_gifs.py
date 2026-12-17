# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors

"""Record the documentation GIFs by driving Blender's real UI with simulated input.

Run from the repository root, with a window (not -b) and event simulation on:

    blender --factory-startup --enable-event-simulate --python scripts/record_gifs.py -- regions
    blender --factory-startup --enable-event-simulate --python scripts/record_gifs.py -- picker

The GIF is written to docs/images/. Blender ignores real input while it records, and
quits when done. Screenshots don't include the mouse pointer, so it is drawn in. The
output size depends on the screen it was recorded on.
"""

import math
import os
import sys
import tempfile

import bmesh
import bpy
import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "scripts"))

from gif_writer import write_gif  # noqa: E402
from tests.blender.extension_loader import load_extension  # noqa: E402

ext = load_extension()
ext.register()
# The splash would catch the simulated input, and it lists the recent files. With
# --factory-startup preferences aren't saved, so these only last for the recording.
bpy.context.preferences.view.show_splash = False
bpy.context.preferences.system.use_region_overlap = False

SIZE = 1024
MAX_WIDTH = 1280
STEP_MS = 40  # frame time while the pointer moves

# Zones and regions of the demo sheet, in pixels from the bottom left.
ZONES = {
    "Painted iron": (0.85, 0.42, 0.25, 1.0),
    "Anodized aluminium": (0.25, 0.6, 0.95, 1.0),
    "Trim strips": (0.95, 0.8, 0.2, 1.0),
}
STRIPS = [
    ("Hazard stripe", (0, 0, 1024, 48)),
    ("Rubber seal", (0, 48, 1024, 96)),
    ("Copper pipe", (0, 96, 1024, 144)),
    ("Steel lip", (0, 144, 1024, 192)),
]
IRON = [
    ("Iron panel large", (0, 704, 512, 1024)),
    ("Iron panel", (0, 512, 512, 704)),
    ("Iron plate A", (0, 352, 256, 512)),
    ("Iron plate B", (256, 352, 512, 512)),
    ("Iron vent", (0, 192, 512, 352)),
]
ALUMINIUM = [
    ("Alu panel", (512, 704, 1024, 1024)),
    ("Alu tall", (512, 192, 768, 704)),
    ("Alu small A", (768, 448, 1024, 704)),
    ("Alu small B", (768, 192, 1024, 448)),
]


# --- The demo texture -------------------------------------------------------------------


def _streaks(rng, h: int, w: int, length: int) -> np.ndarray:
    """Noise smeared along U, like brushed metal."""
    noise = rng.normal(0.0, 1.0, (h, w + length))
    summed = np.cumsum(noise, axis=1)
    return (summed[:, length:] - summed[:, :-length]) / math.sqrt(length)


def _bevel(px: np.ndarray, x0: int, y0: int, x1: int, y1: int, width: int = 6) -> None:
    """Light top and left edges, dark bottom and right ones, and a dark gap around."""
    for i in range(width):
        shade = 0.12 * (1 - i / width)
        px[y1 - 1 - i, x0:x1, :3] += shade
        px[y0 + i, x0:x1, :3] -= shade
        px[y0:y1, x0 + i, :3] += shade * 0.6
        px[y0:y1, x1 - 1 - i, :3] -= shade * 0.6
    px[y0 : y0 + 2, x0:x1, :3] = 0.08
    px[y0:y1, x0 : x0 + 2, :3] = 0.08


def _rivets(px: np.ndarray, x0: int, y0: int, x1: int, y1: int, inset: int = 16) -> None:
    ys, xs = np.mgrid[0:SIZE, 0:SIZE]
    for cx, cy in ((x0 + inset, y0 + inset), (x1 - inset, y0 + inset),
                   (x0 + inset, y1 - inset), (x1 - inset, y1 - inset)):  # fmt: skip
        rows, cols = slice(cy - 8, cy + 8), slice(cx - 8, cx + 8)
        d = np.hypot(xs[rows, cols] - cx, ys[rows, cols] - cy)
        spot = px[rows, cols, :3]
        spot[d < 5] = 0.55
        spot[(d >= 5) & (d < 6.5)] = 0.12


def make_sheet_pixels() -> np.ndarray:
    """RGBA pixels (bottom row first, as Blender stores them)."""
    rng = np.random.default_rng(7)
    px = np.ones((SIZE, SIZE, 4), dtype=np.float32)

    iron = np.array([0.36, 0.33, 0.31])
    px[:, :512, :3] = iron + rng.normal(0, 0.025, (SIZE, 512, 1))
    rust = _streaks(rng, SIZE, 512, 9)
    px[:, :512, 0] += np.clip(rust, 0, None) * 0.03
    alu = np.array([0.27, 0.47, 0.68])
    px[:, 512:, :3] = alu + _streaks(rng, SIZE, 512, 64)[..., None] * 0.02

    y, x = np.mgrid[0:48, 0:SIZE]
    px[0:48, :, :3] = np.where((((x + y) // 24) % 2)[..., None] == 0, [0.95, 0.75, 0.1], 0.08)
    px[48:96, :, :3] = 0.1 + rng.normal(0, 0.01, (48, SIZE, 1))
    tube = np.sin(np.linspace(0, math.pi, 48))[:, None, None]
    px[96:144, :, :3] = np.array([0.55, 0.3, 0.16]) * (0.5 + 0.7 * tube)
    px[144:192, :, :3] = 0.6 + _streaks(rng, 48, SIZE, 64)[..., None] * 0.02

    for _name, (x0, y0, x1, y1) in IRON + ALUMINIUM + STRIPS:
        _bevel(px, x0, y0, x1, y1)
    for _name, rect in IRON[:4] + ALUMINIUM[:1]:
        _rivets(px, *rect)
    for slot in range(5):
        top = 220 + slot * 26
        px[top : top + 12, 40:472, :3] = 0.05
    np.clip(px, 0.0, 1.0, out=px)
    return px


def build_material() -> bpy.types.Material:
    image = bpy.data.images.new("demo_trim_sheet", SIZE, SIZE)
    image.pixels.foreach_set(make_sheet_pixels().ravel())
    image.pack()
    material = bpy.data.materials.new("Demo trim sheet")
    tree = material.node_tree
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    tree.links.new(texture.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    return material


def setup_sheet(obj, material, regions) -> None:
    with bpy.context.temp_override(object=obj):
        bpy.ops.turkey.create_sheet()
        sheet = material.turkey_trim
        for name, color in ZONES.items():
            bpy.ops.turkey.add_zone()
            sheet.zones[-1].name, sheet.zones[-1].color = name, color
        for zone_index, group in regions:
            sheet.new_region_zone_uid = sheet.zones[zone_index].uid
            for name, (x0, y0, x1, y1) in group:
                bpy.ops.turkey.add_region()
                region = sheet.regions[-1]
                region.name = name
                region.uv_min, region.uv_max = (x0 / SIZE, y0 / SIZE), (x1 / SIZE, y1 / SIZE)
                if group is STRIPS:
                    region.tile_axis = "U"
        sheet.active_region_index = 0


def build_machine(material) -> bpy.types.Object:
    """A box with a band at the bottom and top, every face its own UV island."""
    mesh = bpy.data.meshes.new("Machine")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(3.2, 2.0, 2.0), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, 1.0), verts=bm.verts)
    vertical = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.5]
    bmesh.ops.subdivide_edges(bm, edges=vertical, cuts=2, use_grid_fill=True)
    for vert in bm.verts:
        if 0.01 < vert.co.z < 1.99:
            vert.co.z = 0.3 if vert.co.z < 1.0 else 1.7
    for edge in bm.edges:
        edge.seam = True
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material)
    obj = bpy.data.objects.new("Machine", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# --- Recording --------------------------------------------------------------------------


class Recorder:
    """Runs steps on a timer, taking a screenshot after each one."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.steps = []  # (action, delay_ms)
        self.shots = []  # (path, pointer, delay_ms)
        self.pointer = None
        self.crop = None  # (x, y, width, height) in window pixels
        self.tmp = tempfile.mkdtemp(prefix="turkey_gif_")

    @property
    def window(self):
        return bpy.context.window_manager.windows[0]

    def add(self, action, delay_ms: int = STEP_MS) -> None:
        self.steps.append((action, delay_ms))

    def hold(self, ms: int) -> None:
        self.add(None, ms)

    def event(self, type: str, value: str, **keys) -> None:
        x, y = self.pointer
        self.window.event_simulate(type=type, value=value, x=x, y=y, **keys)

    def move_to(self, x: int, y: int) -> None:
        self.pointer = (round(x), round(y))
        self.event("MOUSEMOVE", "NOTHING")

    def glide(self, target, count: int = 12) -> None:
        """Move the pointer to ``target`` (a function giving window x, y) over frames."""
        state = {}

        def step(i):
            def run():
                if i == 0:
                    state["start"] = self.pointer or target()
                    state["end"] = target()
                (x0, y0), (x1, y1) = state["start"], state["end"]
                t = (i + 1) / count
                t = t * t * (3 - 2 * t)
                self.move_to(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)

            return run

        for i in range(count):
            self.add(step(i))

    def press(self, key: str, **mods) -> None:
        def run():
            self.event(key, "PRESS", **mods)
            self.event(key, "RELEASE", **mods)

        self.add(run, 200)

    def drag(self, start, end, count: int = 14, **mods) -> None:
        self.glide(start, 6)
        self.add(lambda: self.event("LEFTMOUSE", "PRESS", **mods), 120)
        self.glide(end, count)
        self.add(lambda: self.event("LEFTMOUSE", "RELEASE", **mods), 300)

    def click(self, target, count: int = 10) -> None:
        self.glide(target, count)
        self.add(lambda: (self.event("LEFTMOUSE", "PRESS"), self.event("LEFTMOUSE", "RELEASE")))

    def start(self) -> None:
        bpy.app.timers.register(self._tick, first_interval=1.0)

    def _tick(self):
        if not self.steps:
            self._finish()
            return None
        action, delay = self.steps.pop(0)
        if action is not None:
            action()
        # Let Blender handle the events and redraw before the screenshot.
        bpy.app.timers.register(lambda: self._shoot(delay), first_interval=0.12)
        return None

    def _shoot(self, delay: int):
        path = os.path.join(self.tmp, f"{len(self.shots):04d}.png")
        with bpy.context.temp_override(window=self.window):
            bpy.ops.screen.screenshot(filepath=path)
        self.shots.append((path, self.pointer, delay))
        bpy.app.timers.register(self._tick, first_interval=0.01)
        return None

    def _finish(self) -> None:
        frames, delays = [], []
        x, y, w, h = self.crop
        factor = max(1, math.ceil(w / MAX_WIDTH))
        w, h = w - w % factor, h - h % factor
        arrow = _arrow(round(22 * bpy.context.preferences.system.pixel_size))
        for path, pointer, delay in self.shots:
            image = bpy.data.images.load(path)
            iw, ih = image.size
            pixels = np.empty(iw * ih * 4, dtype=np.float32)
            image.pixels.foreach_get(pixels)
            bpy.data.images.remove(image)
            rgb = (pixels.reshape(ih, iw, 4)[y : y + h, x : x + w, :3] * 255 + 0.5).astype(
                np.uint8
            )
            rgb = rgb[::-1].copy()  # top row first
            if pointer is not None:
                _draw_arrow(rgb, arrow, pointer[0] - x, h - (pointer[1] - y))
            if factor > 1:
                rgb = rgb.reshape(h // factor, factor, w // factor, factor, 3).mean(axis=(1, 3))
                rgb = (rgb + 0.5).astype(np.uint8)
            frames.append(rgb)
            delays.append(delay)
            os.remove(path)
        out = os.path.join(REPO, "docs", "images", f"{self.name}.gif")
        write_gif(out, frames, delays, keep_colours=[(0, 0, 0), (255, 255, 255)])
        print(f"Wrote {out}: {len(frames)} frames, {frames[0].shape[1]}x{frames[0].shape[0]}")
        bpy.ops.wm.quit_blender()


def _arrow(height: int) -> np.ndarray:
    """Mask of a pointer arrow: 1 = fill, 2 = outline."""
    shape = [(0, 0), (0, 16), (4, 12), (7, 19), (9, 18), (6, 11), (11, 11)]
    scale = height / 19
    size = height + 3
    ys, xs = np.mgrid[0:size, 0:size] + 0.5
    inside = np.zeros((size, size), dtype=bool)
    points = [(px * scale + 1, py * scale + 1) for px, py in shape]
    for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1], strict=True):
        crosses = (ay > ys) != (by > ys)
        at_x = ax + (ys - ay) * (bx - ax) / np.where(by == ay, 1, by - ay)
        inside ^= crosses & (xs < at_x)
    grown = inside.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            grown |= np.roll(np.roll(inside, dy, 0), dx, 1)
    return np.where(inside, 1, np.where(grown, 2, 0)).astype(np.uint8)


def _draw_arrow(rgb: np.ndarray, arrow: np.ndarray, x: int, y: int) -> None:
    x, y = x - 1, y - 1
    h, w = arrow.shape
    top, left = max(0, y), max(0, x)
    bottom, right = min(rgb.shape[0], y + h), min(rgb.shape[1], x + w)
    if top >= bottom or left >= right:
        return
    part = arrow[top - y : bottom - y, left - x : right - x]
    view = rgb[top:bottom, left:right]
    view[part == 1] = 255
    view[part == 2] = 0


# --- The GIFs ---------------------------------------------------------------------------


def find_area(screen, type: str):
    return max((a for a in screen.areas if a.type == type), key=lambda a: a.width * a.height)


def record_regions(rec: Recorder) -> None:
    """Draw regions with the Edit Trim Regions tool, then duplicate them."""
    window = rec.window
    window.workspace = bpy.data.workspaces["UV Editing"]
    obj = bpy.data.objects["Cube"]
    material = build_material()
    obj.data.materials.clear()
    obj.data.materials.append(material)
    setup_sheet(obj, material, [(0, IRON), (2, STRIPS)])
    sheet = material.turkey_trim
    sheet.new_region_zone_uid = sheet.zones[1].uid

    def prepare():
        area = find_area(window.screen, "IMAGE_EDITOR")
        with bpy.context.temp_override(window=window, area=find_area(window.screen, "VIEW_3D")):
            bpy.ops.mesh.select_all(action="DESELECT")  # no UV lines over the sheet
        space = area.spaces.active
        space.image = material.node_tree.nodes["Image Texture"].image
        space.show_region_ui = True
        space.uv_editor.uv_opacity = 0.0  # the cube's UVs would clutter the sheet
        main = next(r for r in area.regions if r.type == "WINDOW")
        with bpy.context.temp_override(window=window, area=area, region=main):
            bpy.ops.image.view_all(fit_view=True)
            bpy.ops.wm.tool_set_by_id(name="turkey.edit_regions", space_type="IMAGE_EDITOR")
        rec.area, rec.main = area, main
        rec.crop = (area.x, area.y, area.width, area.height)

    def show_trim_tab():
        ui = next(r for r in rec.area.regions if r.type == "UI")
        ui.active_panel_category = "Trim"
        # Crop off the empty space below the sheet (the view has been drawn by now).
        area, main = rec.area, rec.main
        bottom = main.y + round(main.view2d.view_to_region(0.0, 0.0, clip=False)[1])
        bottom = max(area.y, bottom - round(30 * bpy.context.preferences.system.pixel_size))
        rec.crop = (area.x, bottom, area.width, area.y + area.height - bottom)

    def at(px: float, py: float):
        """Window position of sheet pixel (px, py): the screen pixel nearby that the
        editor itself maps closest to it, so drags land on exact sheet pixels."""

        def where():
            view2d = rec.main.view2d
            x, y = view2d.view_to_region(px / SIZE, py / SIZE, clip=False)
            candidates = [(round(x) + dx, round(y) + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]

            def error(c):
                u, v = view2d.region_to_view(*c)
                return abs(u * SIZE - px) + abs(v * SIZE - py)

            bx, by = min(candidates, key=error)
            return rec.main.x + bx, rec.main.y + by

        return where

    def report():
        for region in sheet.regions[len(IRON) + len(STRIPS) :]:
            corners = (*region.uv_min, *region.uv_max)
            print("REGION", region.name, [round(c * SIZE) for c in corners])

    rec.add(prepare, 0)
    rec.add(show_trim_tab, 0)
    rec.add(lambda: rec.move_to(*at(760, 860)()), 900)
    # Draw a panel on empty space: edges snap to pixels, the border and other regions.
    # Shift-drag always draws a new region, even when it starts on another one's edge.
    rec.drag(at(512, 1024), at(1024, 704), count=18, shift=True)
    rec.hold(700)
    rec.drag(at(512, 704), at(768, 192), count=18, shift=True)
    rec.hold(700)
    # Duplicate it: the copy goes right beside it.
    rec.glide(at(640, 450), 8)
    rec.press("D", shift=True)
    rec.hold(700)
    # Shorten the copy by dragging its bottom edge up.
    rec.drag(at(896, 192), at(896, 448), count=14)
    rec.hold(600)
    # Duplicate again: there's no room to the right, so it goes below.
    rec.glide(at(896, 576), 8)
    rec.press("D", shift=True)
    rec.hold(1800)
    rec.add(report, 0)


def record_picker(rec: Recorder) -> None:
    """Pick regions in the 3D viewport with Alt+T."""
    window = rec.window
    material = build_material()
    bpy.data.objects.remove(bpy.data.objects["Cube"])
    obj = build_machine(material)
    setup_sheet(obj, material, [(0, IRON), (1, ALUMINIUM), (2, STRIPS)])
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    from bl_ext.turkey_tests.turkey_trimmings.core.picker import fit_sheet

    def select(test):
        bm = bmesh.from_edit_mesh(obj.data)
        for face in bm.faces:
            c = face.calc_center_median()
            face.select_set(test(face, c))
        bmesh.update_edit_mesh(obj.data)

    def prepare():
        area = find_area(window.screen, "VIEW_3D")
        space = area.spaces.active
        space.shading.type = "SOLID"
        space.shading.color_type = "TEXTURE"
        overlay = space.overlay
        overlay.show_floor = overlay.show_axis_x = overlay.show_axis_y = False
        overlay.show_edge_seams = False  # every edge of the demo mesh is a seam
        space.show_region_ui = False
        view = space.region_3d
        view.view_perspective = "PERSP"
        view.view_location = (0.0, 0.0, 1.0)
        view.view_rotation = (0.82, 0.42, 0.18, 0.35)
        view.view_rotation.normalize()
        view.view_distance = 6.5
        main = next(r for r in area.regions if r.type == "WINDOW")
        with bpy.context.temp_override(window=window, area=area, region=main):
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_mode(type="FACE")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.unwrap(margin=0.02)
        rec.area, rec.main = area, main
        rec.crop = (area.x, area.y, area.width, area.height)

    def on_sheet(px: float, py: float):
        def where():
            reg = rec.main
            ui_scale = bpy.context.preferences.system.ui_scale
            rect = fit_sheet(reg.width, reg.height, (SIZE, SIZE), 60 * ui_scale)
            return (reg.x + rect.u_min + px / SIZE * rect.width,
                    reg.y + rect.v_min + py / SIZE * rect.height)  # fmt: skip

        return where

    def in_view(fx: float, fy: float):
        return lambda: (rec.main.x + rec.main.width * fx, rec.main.y + rec.main.height * fy)

    def pick(faces, path, target) -> None:
        rec.add(lambda: select(faces), 500)
        rec.glide(in_view(0.5, 0.45), 6)
        rec.press("T", alt=True)
        for point in path:
            rec.glide(on_sheet(*point), 10)
            rec.hold(250)
        rec.click(on_sheet(*target), 10)
        rec.add(lambda: select(lambda f, c: False), 1400)

    rec.add(prepare, 0)
    rec.add(lambda: rec.move_to(*in_view(0.75, 0.3)()), 800)
    def side(f) -> bool:
        return abs(f.normal.z) < 0.5

    # Each pick: the faces, where the pointer wanders, and the region clicked.
    pick(lambda f, c: side(f) and c.z < 0.31, [(600, 600), (500, 120)], (500, 24))
    pick(lambda f, c: side(f) and 0.31 < c.z < 1.69, [(300, 560)], (256, 860))
    pick(lambda f, c: side(f) and c.z > 1.69, [(700, 300)], (500, 168))
    pick(lambda f, c: f.normal.z > 0.5, [(300, 860)], (768, 864))
    rec.hold(1600)


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    if args not in (["regions"], ["picker"]):
        print("Usage: ... --python scripts/record_gifs.py -- regions|picker")
        bpy.ops.wm.quit_blender()
        return
    rec = Recorder(f"{args[0]}")
    if args[0] == "regions":
        record_regions(rec)
    else:
        record_picker(rec)
    rec.start()


main()
