#!/usr/bin/env python3
"""Check the library for mistakes, and optionally fix the mechanical ones.

    python3 pcm/check.py          # report problems; exit 1 on errors
    python3 pcm/check.py --fix    # fix what can be fixed, then report the rest

Fixed by --fix:
  * 3D model paths that point at a file in 3dmodels/Humpherys.3dshapes/ by any
    other route (absolute path, ${KIPRJMOD}/..., a vendor variable) are
    rewritten to ${HUMPHERYS_LIB}/3dmodels/Humpherys.3dshapes/<file>.
  * Symbol footprint links written with an installed nickname
    (LIB_Humpherys:, PCM_Humpherys:) become Humpherys:.

Errors:
  * a footprint's ${HUMPHERYS_LIB} model file is missing
  * a model path that --fix would rewrite (in check mode)
  * a symbol links to a Humpherys footprint that doesn't exist
  * two symbols share a name

Warnings:
  * a model path that points outside the library (won't work on other machines)
  * model files no footprint uses
"""

import argparse
import re
import sys
from pathlib import PurePosixPath, PureWindowsPath

from libtools import (FOOTPRINT_DIR, FOOTPRINT_PROP_RE, LIB_NAME, MODEL_PREFIX,
                      MODEL_RE, ROOT, STOCK_MODEL_RE, SYMBOL_FILE,
                      footprint_names, model_files, top_level_blocks)

INSTALLED_NICK_RE = re.compile(r"^[A-Za-z0-9]+_" + re.escape(LIB_NAME) + ":")


def rel(p) -> str:
    return str(p.relative_to(ROOT))


def basename(path: str) -> str:
    # Handle both / and \ separators, plus anything after a ${VAR}.
    return PureWindowsPath(PurePosixPath(path).name).name


class Report:
    def __init__(self):
        self.errors, self.warnings, self.fixed = [], [], []

    def error(self, where, msg):
        self.errors.append(f"{where}: {msg}")

    def warn(self, where, msg):
        self.warnings.append(f"{where}: {msg}")


def check_footprints(fix: bool, r: Report) -> set[str]:
    models = model_files()
    used = set()
    for mod in sorted(FOOTPRINT_DIR.glob("*.kicad_mod")):
        text = mod.read_text()
        where = rel(mod)

        def repl(m):
            path = m.group(2)
            if path.startswith(MODEL_PREFIX):
                name = path[len(MODEL_PREFIX):]
                if name in models.values():
                    used.add(name)
                else:
                    r.error(where, f"model file missing: 3dmodels/{LIB_NAME}.3dshapes/{name}")
                return m.group(0)
            if STOCK_MODEL_RE.match(path):
                return m.group(0)
            found = models.get(basename(path).lower())
            if found:
                used.add(found)
                if fix:
                    r.fixed.append(f"{where}: model path -> {MODEL_PREFIX}{found}")
                    return f"{m.group(1)}{MODEL_PREFIX}{found}{m.group(3)}"
                r.error(where, f"model path not normalized: {path} (run pcm/check.py --fix)")
                return m.group(0)
            r.warn(where, f"model is outside the library and won't ship: {path}")
            return m.group(0)

        new = MODEL_RE.sub(repl, text)
        if new != text:
            mod.write_text(new)

    for name in sorted(set(models.values()) - used):
        r.warn(f"3dmodels/{LIB_NAME}.3dshapes/{name}", "not used by any footprint")
    return used


def check_symbols(fix: bool, r: Report) -> None:
    text = SYMBOL_FILE.read_text()
    where = rel(SYMBOL_FILE)
    fps = footprint_names()
    blocks = top_level_blocks(text, "symbol")

    seen = {}
    for _, _, name in blocks:
        seen[name] = seen.get(name, 0) + 1
    for name, count in seen.items():
        if count > 1:
            r.error(where, f"symbol {name!r} is defined {count} times")

    missing_fp = []
    out, last = [], 0
    for start, end, name in blocks:
        block = text[start:end]

        def repl(m):
            link = m.group(2)
            if INSTALLED_NICK_RE.match(link):
                fixed = f"{LIB_NAME}:" + link.split(":", 1)[1]
                if fix:
                    r.fixed.append(f"{where}: {name}: footprint {link} -> {fixed}")
                    link = fixed
                else:
                    r.error(where, f"{name}: footprint link {link} should be {fixed} (run pcm/check.py --fix)")
            if not link:
                missing_fp.append(name)
            elif link.startswith(f"{LIB_NAME}:") and link.split(":", 1)[1] not in fps:
                r.error(where, f"{name}: links to missing footprint {link}")
            return f"{m.group(1)}{link}{m.group(3)}"

        # Only the symbol's own Footprint property, not ones in nested units.
        out.append(text[last:start])
        out.append(FOOTPRINT_PROP_RE.sub(repl, block, count=1))
        last = end
    out.append(text[last:])
    new = "".join(out)
    if new != text:
        SYMBOL_FILE.write_text(new)
    if missing_fp:
        r.warn(where, f"{len(missing_fp)} of {len(blocks)} symbols have no footprint: "
                      + ", ".join(missing_fp))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fix", action="store_true", help="fix what can be fixed automatically")
    ap.add_argument("-q", "--quiet", action="store_true", help="hide warnings")
    a = ap.parse_args()

    r = Report()
    check_footprints(a.fix, r)
    check_symbols(a.fix, r)

    for line in r.fixed:
        print(f"fixed    {line}")
    if not a.quiet:
        for line in r.warnings:
            print(f"warning  {line}")
    for line in r.errors:
        print(f"error    {line}")
    print(f"{len(r.errors)} error(s), {len(r.warnings)} warning(s), {len(r.fixed)} fix(es)")
    return 1 if r.errors else 0


if __name__ == "__main__":
    sys.exit(main())
