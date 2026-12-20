#!/usr/bin/env python3
"""Build a KiCad Plugin and Content Manager (PCM) package from this repo.

The source tree is laid out for local editing:

    symbols/Humpherys.kicad_sym
    footprints/Humpherys.pretty/
    3dmodels/Humpherys.3dshapes/

and footprints reference their 3D models through ${HUMPHERYS_LIB}, which you
point at your clone under Preferences > Configure Paths while editing.

At build time two things are rewritten so the installed package is
self-contained:

  * ${HUMPHERYS_LIB}/3dmodels/  ->  ${KICADnn_3RD_PARTY}/3dmodels/<package dir>/
  * "Humpherys:<fp>" footprint links in symbols -> "<prefix>Humpherys:<fp>",
    where <prefix> must match KiCad's PCM "Library nickname prefix" setting.

Usage:
    python3 pcm/build.py --version 1.0.0 [--download-url URL] [--out dist]
"""

import argparse
import hashlib
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PCM = ROOT / "pcm"

LIB_NAME = "Humpherys"
SOURCE_VAR = "${HUMPHERYS_LIB}"
CONTENT_DIRS = ["symbols", "footprints", "3dmodels"]


def package_dir(identifier: str) -> str:
    # PCM installs into <3rdparty>/<kind>/<identifier with dots as underscores>/
    return identifier.replace(".", "_")


def rewrite_footprints(stage: Path, kicad_major: int, identifier: str) -> None:
    target = f"${{KICAD{kicad_major}_3RD_PARTY}}/3dmodels/{package_dir(identifier)}/"
    for mod in (stage / "footprints").rglob("*.kicad_mod"):
        text = mod.read_text()
        new = text.replace(f"{SOURCE_VAR}/3dmodels/", target)
        if new != text:
            mod.write_text(new)


def rewrite_symbols(stage: Path, nickname_prefix: str) -> None:
    pattern = re.compile(r'(\(property "Footprint" ")' + re.escape(LIB_NAME) + ":")
    for sym in (stage / "symbols").glob("*.kicad_sym"):
        text = sym.read_text()
        new = pattern.sub(rf"\g<1>{nickname_prefix}{LIB_NAME}:", text)
        if new != text:
            sym.write_text(new)


def build(version: str, download_url: str | None, out: Path,
          kicad_major: int, nickname_prefix: str) -> dict:
    meta = json.loads((PCM / "metadata.json").read_text())
    identifier = meta["identifier"]
    version_entry = {
        "version": version,
        "status": "stable",
        "kicad_version": f"{kicad_major}.0",
    }
    meta["versions"] = [version_entry]

    out.mkdir(parents=True, exist_ok=True)
    zip_path = out / f"{package_dir(identifier)}-{version}.zip"

    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for d in CONTENT_DIRS:
            shutil.copytree(ROOT / d, stage / d)
        icon = PCM / "icon.png"
        if icon.exists():
            (stage / "resources").mkdir()
            shutil.copy(icon, stage / "resources" / "icon.png")
        rewrite_footprints(stage, kicad_major, identifier)
        rewrite_symbols(stage, nickname_prefix)
        (stage / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n")

        install_size = 0
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in sorted(stage.rglob("*")):
                if f.is_file():
                    zf.write(f, f.relative_to(stage).as_posix())
                    install_size += f.stat().st_size

    data = zip_path.read_bytes()
    release = dict(version_entry)
    release.update({
        "download_sha256": hashlib.sha256(data).hexdigest(),
        "download_size": len(data),
        "install_size": install_size,
    })
    if download_url:
        release["download_url"] = download_url
    (out / "release.json").write_text(json.dumps(release, indent=2) + "\n")
    print(f"Built {zip_path} ({len(data)} bytes)")
    return release


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", required=True, help="Package version, e.g. 1.0.0")
    ap.add_argument("--download-url", help="Where the zip will be downloadable from")
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    ap.add_argument("--kicad-major", type=int, default=10,
                    help="Minimum KiCad major version; also picks KICADnn_3RD_PARTY")
    ap.add_argument("--nickname-prefix", default="LIB_",
                    help="Must match KiCad's PCM 'Library nickname prefix' setting")
    a = ap.parse_args()
    if not re.fullmatch(r"\d{1,4}(\.\d{1,4}){0,3}", a.version):
        ap.error("PCM versions must look like 1, 1.2, 1.2.3 or 1.2.3.4")
    build(a.version, a.download_url, a.out, a.kicad_major, a.nickname_prefix)


if __name__ == "__main__":
    main()
