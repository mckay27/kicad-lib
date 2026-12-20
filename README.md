# Humpherys KiCad Library

Symbols, footprints and 3D models for parts used in my projects, packaged for
KiCad's **Plugin and Content Manager (PCM)**. Requires **KiCad 11** or newer.

## Install

1. In KiCad, open **Plugin and Content Manager → Manage…** and add this repository:

   ```
   https://mckay27.github.io/kicad-lib/repository.json
   ```

2. Pick it from the repository dropdown and install **Humpherys KiCad Library**.
3. In **Preferences → Plugin and Content Manager**, set **Library nickname prefix**
   to `LIB_`. The library then shows up as `LIB_Humpherys`. The footprint links
   inside its symbols expect that name.

PCM tells you when a new version is available. Every change pushed to `main`
publishes one.

## Contributing parts

### One-time setup

```bash
git clone git@github.com:mckay27/kicad-lib.git
```

```bash
cd kicad-lib && git config core.hooksPath .githooks
```

Then in KiCad:

- **Preferences → Configure Paths**: add `HUMPHERYS_LIB` = the clone's folder.
- **Preferences → Manage Symbol Libraries** and **Manage Footprint Libraries**:
  add `symbols/Humpherys.kicad_sym` and `footprints/Humpherys.pretty` to the
  *global* tables with the nickname **`Humpherys`**. Don't use `LIB_Humpherys`;
  that name belongs to the installed package.

On your own machine you can skip installing the PCM package and use the clone
directly.

### Adding a part from a download

For SnapEDA, Ultra Librarian, SamacSys / Component Search Engine and Digi-Key
downloads, and easyeda2kicad output:

```bash
python3 pcm/import_part.py ~/Downloads/LIB_TPS62130.zip
```

The script puts the footprint, model and symbol in the right places, fixes the
model path, and links the symbol to its footprint. It never overwrites an
existing part without `--force`. Use `--dry-run` to preview. For an
easyeda2kicad folder that holds many parts, pick one with
`--part <symbol name>`.

Then open the part in KiCad, check it (3D model position, pin names, fields
like Datasheet and MPN), and commit.

### Adding a part by hand

1. Save the footprint into `Humpherys.pretty`.
2. Copy the 3D model into `3dmodels/Humpherys.3dshapes/` and pick it in the
   footprint's 3D model settings with the file browser. Any path works; the
   commit hook rewrites it to `${HUMPHERYS_LIB}/3dmodels/Humpherys.3dshapes/<file>`.
3. Add the symbol to `Humpherys.kicad_sym` and pick its footprint from the
   `Humpherys` library.
4. Commit and push.

### What the checks do

`pcm/check.py` runs on every commit through the hook, and in GitHub Actions.

- **Fixes:** 3D model paths that point at a file in the library by any other
  route, and footprint links written as `LIB_Humpherys:` or `PCM_Humpherys:`.
- **Blocks the commit:** missing model files, links to footprints that don't
  exist, and duplicate symbol names.
- **Warns:** models outside the library (they won't ship), model files nothing
  uses, and symbols without a footprint.

Run `python3 pcm/check.py` yourself at any time; `--fix` applies the fixes.

## Layout

```
symbols/Humpherys.kicad_sym       all symbols
footprints/Humpherys.pretty/      all footprints
3dmodels/Humpherys.3dshapes/      STEP/WRL models used by the footprints
pcm/                              package metadata and scripts
.githooks/pre-commit              runs pcm/check.py --fix
```

## Releases

Every push to `main` that touches the library runs the *Release PCM package*
workflow. It checks the library, then builds a package numbered by UTC date and
time (e.g. `2026.1220.1405`). It attaches the package to a GitHub release and
updates `packages.json` and `repository.json` on the `gh-pages` branch, which
GitHub Pages serves. The workflow can also be run by hand from the Actions tab.

The build rewrites `${HUMPHERYS_LIB}` model paths to
`${KICAD11_3RD_PARTY}/3dmodels/com_github_mckay27_kicad-lib/...` and footprint
links to `LIB_Humpherys:`. To build locally:

```bash
python3 pcm/build.py --version 0.0.0
```

The output goes to `dist/`.

## License

CC-BY-SA-4.0. See [LICENSE](LICENSE).
