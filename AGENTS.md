# Turkey Trimmings: Rules for Agents and Contributors

These rules apply to everyone who changes this repository: human contributors and AI
agents. Where a rule is only for agents, it says so. If a rule is wrong or gets in the
way, open an issue or a PR that changes this file. Don't quietly ignore it.

---

## 1. What this project is

Turkey Trimmings is an open source Blender extension for working with **trim sheets**:

- **Trim sheet definitions** are stored in the **material** that uses them. A definition
  holds the sheet's regions, zones (sub-materials such as "brushed iron" or "anodized
  aluminium"), tiling and rotation rules, and its physical size.
- **Paint by numbers**: select faces, click a region on the sheet, and the selection's UVs
  are fitted to that region. Optionally, the material slot is set too.
- **Hotspotting**: UV islands are matched to suitable regions automatically, by aspect
  ratio, real-world size and allowed zones.
- **Overlays**: regions are drawn over the UV editor so you can author and pick them, and
  there may be a picker in the 3D viewport.
- **Asset Browser integration**: trim materials become assets. A small, searchable
  summary of each sheet goes in `asset_data`.

Planned build order (keep PRs in roughly this order):

1. Data model, plus a sidebar panel for editing regions numerically.
2. UV editor overlay that draws the regions.
3. Click-to-apply on selected faces (manual mode).
4. Asset library workflow, with trim data embedded in the materials.
5. Automatic hotspotting.
6. Polish: drag-editing regions, the 3D viewport picker, zone filters.

## 2. Target platform

| Item | Value |
|---|---|
| Blender | **5.3.1** (`blender_version_min = "5.3.0"`) |
| Python | **3.13** (the version bundled with Blender) |
| Package format | **Blender Extension** (`blender_manifest.toml`, `schema_version = "1.0.0"`) |
| License | **GPL-3.0-or-later** (needed for extensions.blender.org) |

- Don't use the legacy add-on format. No `bl_info` dict.
- Don't support older Blender versions unless the maintainers decide to. Don't add
  version-compatibility shims "just in case".
- Never pin `blender_version_max` unless a known breakage requires it.

## 3. Repository layout

```
turkey_trimmings/            # the extension package (this folder is what gets zipped)
  blender_manifest.toml
  __init__.py                # register()/unregister() only, no logic
  props/                     # PropertyGroups: the persistent data model
  ops/                       # Operators
  ui/                        # Panels, menus, UI lists
  tools/                     # WorkSpaceTools
  draw/                      # gpu/blf overlay drawing and draw-handler lifecycle
  core/                      # Pure-Python logic (fitting, scoring, geometry), no bpy
  assets/                    # Asset metadata sync helpers
tests/
  unit/                      # Tests for core/, run with plain Python or inside Blender
  blender/                   # Tests that need bpy, run headless inside Blender
  fixtures/                  # Small .blend and image fixtures (keep them tiny)
scripts/                     # Dev tooling: test runner, GIF recording, release helpers
docs/                        # user and developer documentation
  images/                    # icon and README GIFs (made by scripts/record_gifs.py)
AGENTS.md                    # this file
CLAUDE.md                    # points Claude Code at this file
```

The layout can change as the project grows, but keep these separations:

- **`core/` must not import `bpy`, `bmesh`, `gpu`, `gpu_extras`, `blf` or `mathutils`.**
  `tests/unit/test_layout.py` enforces this. Fitting and scoring math goes here
  so it can be unit tested without Blender. Pass plain data in (tuples, lists, dataclasses)
  and get plain data back.
- **`__init__.py` only registers.** Each subpackage exposes its own `register()` /
  `unregister()` or a `classes` tuple.

## 4. Blender API rules

### 4.1 Extension requirements
- **Use relative imports only** inside the package (`from . import props`,
  `from ..core import fit`). Extensions are loaded under `bl_ext.<repo>.<id>`, so absolute
  imports of the package name will break.
- **Never write into the extension's install directory.** For user data (caches,
  exported presets) use `bpy.utils.extension_path_user(__package__, create=True)`.
- **No network access** unless it is declared in the manifest and gated on
  `bpy.app.online_access`. The current plan has no network features.
- **Bundle no third-party Python wheels** unless the maintainers agree. If they do, declare
  them under `wheels` in the manifest and check their licenses are GPL-compatible.
- Declare `permissions` in the manifest only for what is used. For example, `files` is
  needed if we read or write image or library files outside Blender's own I/O.

### 4.2 Registration and lifecycle
- `register()` and `unregister()` must mirror each other exactly. Everything you add
  (classes, properties on `bpy.types.*`, draw handlers, keymaps, timers, `bpy.app.handlers`
  callbacks, `msgbus` subscriptions) must be removed in reverse order in `unregister()`.
- Enabling, disabling and re-enabling the extension in one session must work without
  errors. A test should cover this (see §7).
- **Don't touch `bpy.context` or `bpy.data` at import time or in `register()`.** Use
  `bpy.app.timers` or a `load_post` handler for deferred setup. The one exception is
  `bpy.context.window_manager.keyconfigs.addon`, which is the only way to add default
  shortcuts. Keep those in `ui/keymaps.py`, store each keymap item, and remove them in
  `unregister()`.
- Store draw handler handles at module level and remove them in `unregister()`.
- Mark `bpy.app.handlers` callbacks with `@bpy.app.handlers.persistent` only if they really
  need to survive file loads.

### 4.3 Naming
- Operator idnames: `turkey.<verb>_<noun>`, for example `turkey.apply_region`.
- Class names follow Blender conventions with the `TURKEY_` prefix: `TURKEY_OT_apply_region`,
  `TURKEY_PT_trim_sheet`, `TURKEY_UL_regions`, `TURKEY_MT_...`.
- PropertyGroup classes: `TurkeyTrimSheet`, `TurkeyTrimRegion`, ...
- Every user-facing operator and property has a clear `bl_label` / `name` and a
  `bl_description` / `description`. Tooltips are documentation.

### 4.4 The data model is a file format
Trim definitions live in users' .blend files and asset libraries, so **every
PropertyGroup attribute name, enum identifier and type is part of a persistent file
format.**

- The main data lives on the material, for example
  `bpy.types.Material.turkey_trim = PointerProperty(type=TurkeyTrimSheet)`. Settle the
  final attribute name before the first release. After that it can never change.
- The root PropertyGroup has an integer `data_version`. If a change alters the meaning
  or layout of stored data, bump it and add a migration that runs on file load and
  upgrades older data in place.
- **Don't rename or remove** stored properties or enum items without a migration. Adding
  new properties with sensible defaults is fine.
- **Enum values are stored by their number, not their identifier.** Every stored enum item
  has an explicit, permanent number (`("U", "U", "...", 1)`), and retired numbers are never
  reused. Reordering items is safe; renumbering silently loses data. This was verified on
  5.3.1.
- **Unset properties are not saved,** and reading one returns the *current* default. So
  `data_version` defaults to `0` and is written explicitly when data is created. Otherwise
  old files would look up to date. The full format is in [docs/data-model.md](docs/data-model.md).
- Store UV rectangles in normalised 0–1 space. Store pixel sizes and physical sizes
  (metres) separately. Don't store values that can be derived from others.
- If the extension is not installed, the data must still survive as raw ID properties.
  Don't rely on anything that would be lost in that case.

### 4.5 Asset metadata
- `material.asset_data` gets a **summary only**: flags, zone names, physical size and the
  data version. The material's own PropertyGroup holds the real data.
- Asset metadata custom properties **must not contain ID pointers**. Keep them to plain
  ints, floats, strings and arrays of those.
- Add plain **tags** (e.g. `trim`, zone names) so the Asset Browser's built-in search works.
- One function syncs the summary from the material data. Call it explicitly, from an
  operator or on save. Never call it from a draw callback.

### 4.6 Drawing (gpu / blf)
- Use only the `gpu`, `gpu_extras` and `blf` modules. `bgl` no longer exists.
- Use the built-in shaders by name (`gpu.shader.from_builtin('UNIFORM_COLOR')`,
  `'POLYLINE_UNIFORM_COLOR'`, `'IMAGE'`, ...). Check the names against the Blender source
  before using one.
- Draw callbacks must be **cheap and side-effect free**. They never modify `bpy.data`,
  never call operators and never build bmesh. Cache GPU batches, and rebuild them only
  when the data changes.
- Convert between UV and pixel space with `region.view2d.view_to_region(..., clip=False)`
  and `region_to_view`. Don't convert by hand.
- Draw handlers must check that the context is valid (correct space, an active trim
  sheet exists) and return early if not.

### 4.7 Operators and mesh editing
- Every operator has a `poll()` that checks mode, object type and that the needed data
  exists.
- Operators that change data use `bl_options = {'REGISTER', 'UNDO'}`.
- Edit mode work uses `bmesh.from_edit_mesh()` and ends with
  `bmesh.update_edit_mesh()`. Don't toggle object/edit mode to sync data.
- Don't keep Python references to `bpy.types.ID`, bmesh elements or RNA structs across
  operator calls, undo steps or file loads. They become invalid and can crash Blender.
  Store names or indices instead, and look them up again each time.
- Report user-facing problems with `self.report({'WARNING'|'ERROR'}, ...)` and return
  `{'CANCELLED'}`. Never let an exception reach the user as a traceback for an expected
  situation, such as no faces selected.

### 4.8 Verify, don't guess
The Blender Python API changes between releases, and a lot of online material (forums,
older tutorials, model training data) is out of date. When you're unsure about an API:

1. Check the Blender 5.3 Python API docs (https://docs.blender.org/api/5.3/).
2. Check the Blender source for 5.3.1. The relevant parts are mainly under `scripts/` and
   `source/blender/python/`, and `source/blender/makesrna/` for RNA properties.
3. Run a short headless script in Blender 5.3.1 to confirm it works.

Don't add an API call you haven't checked one of these ways.

## 5. Code style

- Follow PEP 8, with a line length of 100. Use **ruff** for linting and formatting (it
  is configured in `pyproject.toml`). Code must pass `ruff check` and
  `ruff format --check`.
- Use type hints on everything in `core/`. Elsewhere use them where they help. Blender
  property annotations (`name: StringProperty(...)`) are not type hints. Don't mix the two
  up.
- Start every source file with an SPDX header:
  ```python
  # SPDX-License-Identifier: GPL-3.0-or-later
  # SPDX-FileCopyrightText: 2026 Turkey Trimmings contributors
  ```
- Keep functions small. Geometry and math go in `core/`; `ops/` handles Blender glue.
- Comments explain *why*, not *what*. Leave out commented-out code and TODOs that have
  no linked issue.
- UI strings are plain, short and in sentence case ("Apply region", not "APPLY REGION!").

## 6. Clean room policy

There are commercial trim sheet add-ons (e.g. Trim Mapper, Trimmer, Zen UV). You may use
them to study UX, but **never copy, decompile or paraphrase their code, assets or
documentation.** All code here must be original, or come from a GPL-compatible source
that is credited in the file header and in `THIRD_PARTY.md`.

## 7. Testing

> CI is not set up yet. Until it is, run everything below locally before a PR.

All tests run **headless** in Blender 5.3.1:

```powershell
# Windows (path to the Blender executable may differ per machine)
& "C:\Blender\blender-5.3.1-windows-x64\blender.exe" -b --factory-startup --python-exit-code 1 --python scripts/run_tests.py

# Only tests whose names contain "register"
& blender.exe -b --factory-startup --python scripts/run_tests.py -- -k register
```

- `--factory-startup` keeps the user's own preferences and add-ons out of test runs.
- `--python-exit-code 1` makes a Python error fail the run (the CI exit code is non-zero).
- Tests use the standard library's `unittest`, so they need no extra installs. They also
  work under pytest.
- `tests/unit/` must also run with plain Python (`python scripts/run_tests.py`). The
  runner skips `tests/blender/` when `bpy` is missing. This is why `core/` must not
  import Blender modules.
- `tests/blender/` loads the package as `bl_ext.turkey_tests.turkey_trimmings` (see
  `extension_loader.py`), the same way installed extensions are loaded. That means an
  absolute import inside the package fails in the tests too.
- **Tests must not write to the user's real Blender config.** Never call
  `extension_path_user(..., create=True)` or save preferences in a test. To try a full
  install of the built zip, point `BLENDER_USER_RESOURCES` at a throwaway folder first:
  ```powershell
  $env:BLENDER_USER_RESOURCES = "<temp folder>"
  & blender.exe --factory-startup --command extension install-file -r user_default --enable dist/turkey_trimmings-<version>.zip
  ```
- Required tests:
  - register → unregister → register runs with no errors and no leftover properties or
    handlers.
  - Round-trip: create a trim sheet, save the .blend, reload it, and check that the data
    is identical.
  - Any new `data_version` migration, run against a fixture saved by the previous version.
  - Fitting and scoring functions in `core/`, including degenerate input (zero-area
    islands, zero-size regions, non-quad islands).
- Validate the package before every release, and in CI:
  ```powershell
  & blender.exe --command extension validate turkey_trimmings
  & blender.exe --command extension build --source-dir turkey_trimmings --output-dir dist
  ```

A change is not finished until the tests pass. Don't mark work as done, or merge it,
while tests are failing or were skipped. Say so plainly instead.

## 8. Git and releases

- **Branches**: `main` is always releasable. Do the work on short-lived branches
  (`feat/...`, `fix/...`, `docs/...`, `chore/...`) and merge them via PR.
- **Commits**: use the [Conventional Commits](https://www.conventionalcommits.org/) style:
  `feat(ops): add apply-region operator`, `fix(draw): remove handler on unregister`. Keep
  each commit to one logical change.
- **Versioning**: follow [SemVer](https://semver.org/). The version in
  `blender_manifest.toml` is the only place it is set. Any change to stored data that is
  not backward compatible is a **major** version bump, even with a migration.
- **Changelog**: every user-visible change adds a line under `## [Unreleased]` in
  `CHANGELOG.md` ([Keep a Changelog](https://keepachangelog.com/) format).
- **Releases**: tag them `vX.Y.Z`, and follow [docs/releasing.md](docs/releasing.md).
  Every release states the Blender version and operating system it was tested with,
  both in its `CHANGELOG.md` section and at the top of the GitHub release notes. Only
  state what was really run. The zip is built with `blender --command extension build`
  and attached to the GitHub release; until CI does this, it's done by hand. Never
  commit built zips.
- **Documentation GIFs** are recorded with `scripts/record_gifs.py`, never by hand from a
  personal setup: the script uses a generated demo scene, so no personal files, paths
  or recent-file lists end up in them. Look through new GIFs before committing them.
- **Never commit**: `spec.txt`, `dist/`, `__pycache__/`, `*.blend1` / `*.blend@` backups,
  personal textures, or large binaries. Test fixtures must be small. If a texture is
  needed, generate it in the test.
- No secrets, tokens or personal paths in any committed file. Use paths relative to the
  repository.

## 9. Rules for AI agents

These are in addition to everything above.

1. **Stay inside the allowed locations.** You may read and write only in this
   repository, read the Blender 5.3.1 source tree, and run the Blender 5.3.1 executable.
   You may also use the web for documentation. Don't touch any other part of the machine.
2. **Read before you write.** Before changing a module, read it and the modules that use
   it. Follow the patterns already in the repository.
3. **Verify APIs** as described in §4.8. If you couldn't verify one, say so.
4. **Run the tests** (§7) after every change that can affect behaviour, and report the
   real result. If you couldn't run something, say that you didn't.
5. **Ask first** before you:
   - change the persistent data model (§4.4), add a manifest permission, or add a
     dependency;
   - delete files, rewrite history, force-push, or change CI and release configuration;
   - make decisions about UX or scope that the planned build order (§1) doesn't cover.
6. **Commit only when asked.** Use the repository's configured git identity. Never change
   git config, and never push unless asked.
7. **Keep changes small and focused.** No drive-by refactors, reformatting of code you
   didn't touch, or speculative abstractions.
8. **Don't add placeholder or fake features.** Don't leave a stub that looks finished.
   If something isn't implemented, raise `NotImplementedError` or leave it out, and say so.
9. **Keep this file up to date.** If a decision changes the rules above (layout, naming,
   tooling), update `AGENTS.md` in the same PR.
