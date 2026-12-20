#!/usr/bin/env python3
"""Add a built release to the PCM repository index (packages.json + repository.json).

Run against a checkout of the gh-pages branch:

    python3 pcm/update_index.py --release dist/release.json --site site \
        --base-url https://mckay27.github.io/kicad-lib
"""

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

PCM = Path(__file__).resolve().parent


def version_key(v: str) -> tuple:
    return tuple(int(p) for p in v.split("."))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", type=Path, required=True)
    ap.add_argument("--site", type=Path, required=True)
    ap.add_argument("--base-url", required=True)
    a = ap.parse_args()

    meta = json.loads((PCM / "metadata.json").read_text())
    release = json.loads(a.release.read_text())
    assert "download_url" in release, "release.json needs a download_url"

    packages_path = a.site / "packages.json"
    old_versions = []
    if packages_path.exists():
        for pkg in json.loads(packages_path.read_text()).get("packages", []):
            if pkg["identifier"] == meta["identifier"]:
                old_versions = pkg.get("versions", [])

    versions = [v for v in old_versions if v["version"] != release["version"]]
    versions.append(release)
    versions.sort(key=lambda v: version_key(v["version"]), reverse=True)

    meta.pop("$schema", None)
    meta["versions"] = versions
    a.site.mkdir(parents=True, exist_ok=True)
    packages_bytes = (json.dumps({"packages": [meta]}, indent=2) + "\n").encode()
    packages_path.write_bytes(packages_bytes)

    now = int(time.time())
    repo = {
        "$schema": "https://go.kicad.org/pcm/schemas/v1#/definitions/Repository",
        "name": "Humpherys KiCad Library",
        "maintainer": meta["maintainer"],
        "packages": {
            "url": f"{a.base_url.rstrip('/')}/packages.json",
            "sha256": hashlib.sha256(packages_bytes).hexdigest(),
            "update_timestamp": now,
            "update_time_utc": datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        },
    }
    (a.site / "repository.json").write_text(json.dumps(repo, indent=2) + "\n")
    print(f"Index now lists {len(versions)} version(s); newest {versions[0]['version']}")


if __name__ == "__main__":
    main()
