# Making a release

Releases are made by hand until CI is set up. Every release says which Blender version,
and on which operating system, it was tested with. Users rely on that, so only write
down what was really run.

## 1. Check main

On an up-to-date `main` with a clean working tree, in Blender 5.3.x:

```sh
blender -b --factory-startup --python-exit-code 1 --python scripts/run_tests.py
blender --factory-startup --command extension validate turkey_trimmings
```

Both must pass. Then try the extension by hand in that Blender: create a sheet, draw
regions, apply with Alt+T and the Apply Trim tool, and hotspot.

## 2. Set the version

Pick the version by [SemVer](https://semver.org/). A change to stored data that isn't
backward compatible is a major version, even with a migration. Set it in
`turkey_trimmings/blender_manifest.toml`, the only place the version lives.

## 3. Update the changelog

In `CHANGELOG.md`, rename `## [Unreleased]` to the version and date, add the tested
line under it, and start a new empty `## [Unreleased]` above:

```markdown
## [Unreleased]

## [0.1.0] - 2026-12-17

Tested with Blender 5.3.1 on Windows 11.

### Added
...
```

## 4. Refresh the GIFs (if the UI changed)

```sh
blender --factory-startup --enable-event-simulate --python scripts/record_gifs.py -- picker
blender --factory-startup --enable-event-simulate --python scripts/record_gifs.py -- regions
```

Look through the new GIFs before committing them.

## 5. Build and test the zip

The output folder must exist first:

```sh
mkdir -p dist
blender --factory-startup --command extension build --source-dir turkey_trimmings --output-dir dist
```

Install the zip into a throwaway Blender user folder, so your own setup isn't touched,
and check that it enables:

```powershell
$env:BLENDER_USER_RESOURCES = "<empty temp folder>"
blender --factory-startup --command extension install-file -r user_default --enable dist/turkey_trimmings-<version>.zip
```

Never commit `dist/`.

## 6. Tag and publish

```sh
git commit -am "chore(release): v0.1.0"
git tag -a v0.1.0 -m "Turkey Trimmings 0.1.0"
git push origin main v0.1.0
```

Create the GitHub release from the tag, with the zip attached. The notes start with the
tested line, followed by that version's changelog section:

```sh
gh release create v0.1.0 dist/turkey_trimmings-0.1.0.zip --title "Turkey Trimmings 0.1.0" --notes-file notes.md
```

where `notes.md` is, for example:

```markdown
**Tested with Blender 5.3.1 on Windows 11.** Needs Blender 5.3 or newer.

### Added
...
```
