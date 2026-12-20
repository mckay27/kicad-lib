# Humpherys KiCad Library

Symbols, footprints and 3D models for parts used in my projects, packaged for
KiCad's **Plugin and Content Manager (PCM)**. Requires KiCad 10 or newer.

## Install

1. In KiCad, open **Plugin and Content Manager → Manage…** and add this repository:

   ```
   https://mckay27.github.io/kicad-lib/repository.json
   ```

2. Pick it from the repository dropdown and install **Humpherys KiCad Library**.
3. In **Preferences → Plugin and Content Manager**, set **Library nickname prefix**
   to `LIB_`. The library then shows up as `LIB_Humpherys`.

   The prefix applies to every PCM library, and the footprint links inside this
   library's symbols are built for `LIB_`. If you keep a different prefix,
   rebuild with `--nickname-prefix` to match (see below).

PCM tells you when a new version is available.

## Layout

```
symbols/Humpherys.kicad_sym       all symbols
footprints/Humpherys.pretty/      all footprints
3dmodels/Humpherys.3dshapes/      STEP/WRL models used by the footprints
pcm/                              package metadata and build scripts
```

## Editing the library

Install the PCM package for day-to-day use, and edit a git clone. Don't add the
clone to your library tables under the same nickname as the installed package.

- Under **Preferences → Configure Paths**, set `HUMPHERYS_LIB` to the clone's path.
- Footprints reference models as `${HUMPHERYS_LIB}/3dmodels/Humpherys.3dshapes/<file>`.
  The build rewrites this to the PCM install location.
- In a symbol's Footprint field, use `Humpherys:<footprint>`. The build adds the
  nickname prefix.
- To try the library from the clone, add `symbols/Humpherys.kicad_sym` and
  `footprints/Humpherys.pretty` to a *project's* library tables under another
  nickname.

## Releasing

```bash
git tag v1.0.0
git push origin v1.0.0
```

The `Release PCM package` workflow then:

1. builds the zip with `pcm/build.py`,
2. attaches it to a GitHub release, and
3. updates `packages.json` and `repository.json` on the `gh-pages` branch, which
   GitHub Pages serves.

To build locally:

```bash
python3 pcm/build.py --version 1.0.0
```

The output goes to `dist/`.

## License

CC-BY-SA-4.0. See [LICENSE](LICENSE).
