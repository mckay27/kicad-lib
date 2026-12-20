#!/usr/bin/env python3
"""Import a downloaded part (symbol, footprint, 3D model) into the library.

Works with the KiCad downloads from SnapEDA, Ultra Librarian, SamacSys /
Component Search Engine and Digi-Key, and with easyeda2kicad's output folder.
Point it at the zip or the extracted folder:

    python3 pcm/import_part.py ~/Downloads/LIB_TPS62130.zip
    python3 pcm/import_part.py ~/Documents/Kicad/easyeda2kicad --part TPS62130
    python3 pcm/import_part.py part.zip --dry-run

What it does:
  * footprints go to footprints/Humpherys.pretty/, models to
    3dmodels/Humpherys.3dshapes/, symbols are appended to Humpherys.kicad_sym
  * model paths become ${HUMPHERYS_LIB}/3dmodels/Humpherys.3dshapes/<file>;
    a footprint without a model gets one if the download has a matching model
  * symbol footprint links are pointed at Humpherys:<footprint>
  * if kicad-cli is installed, the libraries are test-loaded afterwards and
    the import is rolled back if they don't load

Existing parts are never overwritten unless you pass --force.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from libtools import (FOOTPRINT_DIR, FOOTPRINT_PROP_RE, LIB_NAME, MODEL_DIR,
                      MODEL_EXTS, MODEL_PREFIX, MODEL_RE, STOCK_MODEL_RE,
                      SYMBOL_FILE, footprint_names, model_files,
                      top_level_blocks)


def basename(path: str) -> str:
    return PurePosixPath(path.replace("\\", "/")).name


def read_source(src: Path) -> dict[str, bytes]:
    """Map of file name -> bytes from a zip or folder (folder structure dropped)."""
    files: dict[str, bytes] = {}

    def add(name: str, data: bytes):
        name = basename(name)
        if not name or name.startswith(".") or "__MACOSX" in name:
            return
        if name in files and files[name] != data:
            print(f"note: several different files named {name}; using the first")
            return
        files.setdefault(name, data)

    if src.is_dir():
        for p in sorted(src.rglob("*")):
            if p.is_file() and "__MACOSX" not in p.parts:
                add(p.name, p.read_bytes())
    elif zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as zf:
            for info in zf.infolist():
                if not info.is_dir() and "__MACOSX" not in info.filename:
                    add(info.filename, zf.read(info))
    else:
        sys.exit(f"{src}: not a folder or zip file")
    return files


def model_block(name: str) -> str:
    return (f'\t(model "{MODEL_PREFIX}{name}"\n'
            "\t\t(offset\n\t\t\t(xyz 0 0 0)\n\t\t)\n"
            "\t\t(scale\n\t\t\t(xyz 1 1 1)\n\t\t)\n"
            "\t\t(rotate\n\t\t\t(xyz 0 0 0)\n\t\t)\n"
            "\t)\n")


class Plan:
    def __init__(self, force: bool):
        self.force = force
        self.writes: dict[Path, bytes] = {}
        self.lines: list[str] = []
        self.conflicts: list[str] = []

    def write(self, path: Path, data: bytes, what: str):
        if path.exists():
            if path.read_bytes() == data:
                self.lines.append(f"same     {what} (already in library)")
                return
            if not self.force:
                self.conflicts.append(f"{what} already exists and differs (use --force to replace)")
                return
            self.lines.append(f"replace  {what}")
        else:
            self.lines.append(f"add      {what}")
        self.writes[path] = data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", type=Path, help="zip file or folder")
    ap.add_argument("--part", action="append", default=[],
                    help="only import this symbol (and its footprint and model); repeatable")
    ap.add_argument("--force", action="store_true", help="replace parts that already exist")
    ap.add_argument("--dry-run", action="store_true", help="show what would happen")
    a = ap.parse_args()

    files = read_source(a.source.expanduser())
    syms = {n: d.decode("utf-8") for n, d in files.items() if n.endswith(".kicad_sym")}
    fps = {n[:-len(".kicad_mod")]: d.decode("utf-8") for n, d in files.items() if n.endswith(".kicad_mod")}
    models = {n: d for n, d in files.items() if PurePosixPath(n).suffix.lower() in MODEL_EXTS}
    legacy = [n for n in files if PurePosixPath(n).suffix.lower() in {".lib", ".mod", ".dcm"}]

    # Collect symbol blocks.
    symbols: list[tuple[str, str]] = []
    for text in syms.values():
        for start, end, name in top_level_blocks(text, "symbol"):
            symbols.append((name, text[start:end]))
    if a.part:
        wanted = set(a.part)
        symbols = [(n, b) for n, b in symbols if n in wanted]
        missing = wanted - {n for n, _ in symbols}
        if missing:
            sys.exit(f"not found in {a.source}: {', '.join(sorted(missing))}")
        # Keep only the footprints those symbols link to.
        linked = set()
        for _, block in symbols:
            m = FOOTPRINT_PROP_RE.search(block)
            if m and m.group(2):
                linked.add(m.group(2).split(":", 1)[-1])
        fps = {n: t for n, t in fps.items() if n in linked}

    if not symbols and not fps:
        if syms and not a.part:
            sys.exit(f"Couldn't read any symbols from {', '.join(syms)}; is the file complete?")
        if legacy:
            sys.exit("Only KiCad 5 files (.lib/.mod) found. Download the KiCad 6+ "
                     "format, or open them in KiCad and save as .kicad_sym/.kicad_mod.")
        sys.exit("No .kicad_sym or .kicad_mod files found.")

    lib_models = model_files()
    import_models = {n.lower(): n for n in models}
    plan = Plan(a.force)
    used_models: set[str] = set()

    # Footprints and their model paths.
    for fp_name, text in sorted(fps.items()):
        def repl(m):
            path = m.group(2)
            if STOCK_MODEL_RE.match(path):
                return m.group(0)
            key = basename(path).lower()
            if key in import_models:
                name = import_models[key]
                used_models.add(name)
            elif key in lib_models:
                name = lib_models[key]
            else:
                plan.lines.append(f"warning  {fp_name}: model {path} isn't in the download")
                return m.group(0)
            return f"{m.group(1)}{MODEL_PREFIX}{name}{m.group(3)}"

        new = MODEL_RE.sub(repl, text)
        if not MODEL_RE.search(new):
            # No model reference: attach one if the download has an obvious match.
            same_stem = [n for n in models if PurePosixPath(n).stem.lower() == fp_name.lower()]
            candidates = same_stem or (list(models) if len(models) == 1 else [])
            step_first = sorted(candidates, key=lambda n: PurePosixPath(n).suffix.lower() not in {".step", ".stp"})
            if step_first:
                name = step_first[0]
                used_models.add(name)
                body = new.rstrip()
                assert body.endswith(")")
                new = body[:-1].rstrip("\n") + "\n" + model_block(name) + ")\n"
                plan.lines.append(f"note     {fp_name}: attached model {name} (check its position in the 3D viewer)")
        plan.write(FOOTPRINT_DIR / f"{fp_name}.kicad_mod", new.encode(), f"footprint {fp_name}")

    # Models: those the footprints use, plus same-named siblings (easyeda2kicad
    # writes both .wrl and .step). Without --part, take everything.
    if a.part:
        stems = {PurePosixPath(n).stem.lower() for n in used_models}
        chosen = [n for n in models if PurePosixPath(n).stem.lower() in stems]
    else:
        chosen = list(models)
    for name in sorted(chosen):
        plan.write(MODEL_DIR / name, models[name], f"model {name}")

    # Symbols.
    lib_text = SYMBOL_FILE.read_text()
    existing = {name: (s, e) for s, e, name in top_level_blocks(lib_text, "symbol")}
    all_fps = footprint_names() | set(fps)
    appended: list[str] = []
    for name, block in symbols:
        def link(m):
            value = m.group(2)
            fp = value.split(":", 1)[-1]
            if fp in all_fps:
                return f"{m.group(1)}{LIB_NAME}:{fp}{m.group(3)}"
            if not value and len(fps) == 1:
                return f"{m.group(1)}{LIB_NAME}:{next(iter(fps))}{m.group(3)}"
            if value:
                plan.lines.append(f"warning  {name}: footprint {value} isn't in the library or the download")
            return m.group(0)

        block = FOOTPRINT_PROP_RE.sub(link, block, count=1)
        if name in existing:
            s, e = existing[name]
            if lib_text[s:e] == block:
                plan.lines.append(f"same     symbol {name} (already in library)")
                continue
            if not a.force:
                plan.conflicts.append(f"symbol {name} already exists and differs (use --force to replace)")
                continue
            lib_text = lib_text[:s] + block + lib_text[e:]
            existing = {n: (s2, e2) for s2, e2, n in top_level_blocks(lib_text, "symbol")}
            plan.lines.append(f"replace  symbol {name}")
        else:
            appended.append(block)
            plan.lines.append(f"add      symbol {name}")
    if appended:
        body = lib_text.rstrip()
        assert body.endswith(")")
        lib_text = body[:-1].rstrip("\n") + "\n" + "".join(f"\t{b}\n" for b in appended) + ")\n"
    if lib_text != SYMBOL_FILE.read_text():
        plan.writes[SYMBOL_FILE] = lib_text.encode()

    for line in plan.lines:
        print(line)
    if legacy:
        print(f"skipped  KiCad 5 files: {', '.join(legacy)}")
    if plan.conflicts:
        for c in plan.conflicts:
            print(f"conflict {c}")
        print("Nothing written.")
        return 1
    if a.dry_run or not plan.writes:
        print("Dry run; nothing written." if a.dry_run else "Nothing to do.")
        return 0

    # Write, then test-load with kicad-cli if available; roll back on failure.
    backups = {p: p.read_bytes() if p.exists() else None for p in plan.writes}
    for path, data in plan.writes.items():
        path.write_bytes(data)
    if not validate():
        for path, old in backups.items():
            if old is None:
                path.unlink()
            else:
                path.write_bytes(old)
        print("KiCad couldn't load the result; the import was rolled back.")
        return 1

    print(f"Imported into {LIB_NAME}. Open the part in KiCad to review it, then commit.")
    return 0


def validate() -> bool:
    cli = shutil.which("kicad-cli")
    if not cli:
        print("note     kicad-cli not found; skipped test-loading the libraries")
        return True
    with tempfile.TemporaryDirectory() as tmp:
        for args in (["sym", "export", "svg", "-o", tmp, str(SYMBOL_FILE)],
                     ["fp", "export", "svg", "-o", tmp, str(FOOTPRINT_DIR)]):
            res = subprocess.run([cli, *args], capture_output=True, text=True)
            if res.returncode != 0:
                print(res.stdout[-2000:], res.stderr[-2000:], sep="\n")
                return False
    return True


if __name__ == "__main__":
    sys.exit(main())
