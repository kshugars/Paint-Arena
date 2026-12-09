"""Load left/right mirrored Board 2 artwork mappings for Bloom and Whirl."""
from __future__ import annotations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
GEOMETRY_DIR = HERE / "artwork_geometry"

def load_horizontal_mirror_mapping(board: str) -> dict:
    key = str(board).strip().lower()
    if key not in {"bloom", "whirl"}:
        raise KeyError(f"No horizontal mirror mapping for board: {board}")
    path = GEOMETRY_DIR / f"{key}_board2_horizontal_mirror_v1.json"
    return json.loads(path.read_text(encoding="utf-8"))
