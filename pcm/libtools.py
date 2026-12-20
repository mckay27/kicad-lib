"""Shared paths and helpers for the library scripts."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB_NAME = "Humpherys"
SOURCE_VAR = "${HUMPHERYS_LIB}"

SYMBOL_FILE = ROOT / "symbols" / f"{LIB_NAME}.kicad_sym"
FOOTPRINT_DIR = ROOT / "footprints" / f"{LIB_NAME}.pretty"
MODEL_DIR = ROOT / "3dmodels" / f"{LIB_NAME}.3dshapes"
MODEL_PREFIX = f"{SOURCE_VAR}/3dmodels/{LIB_NAME}.3dshapes/"

MODEL_EXTS = {".step", ".stp", ".wrl", ".stpz", ".igs", ".iges"}

MODEL_RE = re.compile(r'(\(model ")([^"]*)(")')
FOOTPRINT_PROP_RE = re.compile(r'(\(property "Footprint" ")([^"]*)(")')
# KiCad's own 3D model library, e.g. ${KICAD11_3DMODEL_DIR}; KiCad resolves
# older versioned names too.
STOCK_MODEL_RE = re.compile(r"^\$\{KICAD\d+_3DMODEL_DIR\}/")


def top_level_blocks(text: str, head: str) -> list[tuple[int, int, str]]:
    """Find the root's direct children that start with `(head "name"`.

    Returns (start, end, name) for each, with text[start:end] being the whole
    block. Quoted strings (with backslash escapes) are skipped so parentheses
    inside them don't count.
    """
    blocks = []
    depth = 0
    i = 0
    n = len(text)
    start = None
    while i < n:
        c = text[i]
        if c == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c == "(":
            depth += 1
            if depth == 2:
                start = i
        elif c == ")":
            if depth == 2 and start is not None:
                m = re.match(r'\(\s*' + re.escape(head) + r'\s+"((?:[^"\\]|\\.)*)"', text[start:i])
                if m:
                    blocks.append((start, i + 1, m.group(1)))
                start = None
            depth -= 1
        i += 1
    return blocks


def model_files() -> dict[str, str]:
    """Model file names in the library, keyed by lower-case name."""
    return {p.name.lower(): p.name for p in MODEL_DIR.iterdir() if p.is_file()}


def footprint_names() -> set[str]:
    return {p.stem for p in FOOTPRINT_DIR.glob("*.kicad_mod")}
