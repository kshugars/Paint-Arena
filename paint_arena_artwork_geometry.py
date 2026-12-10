"""Artwork-pixel geometry for Paint Arena board renderers.

This layer is deliberately separate from gameplay board geometry. It never
changes movement, line-of-sight, or collision edge definitions.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
GEOMETRY_DIR = HERE / "artwork_geometry"
SUPPORTED_ARTWORK_GEOMETRY = {"keep": "keep_board2_wall_geometry_v4.json"}


def load_artwork_wall_geometry(board: str, width: int = 5400, height: int = 5400) -> dict[str, Any]:
    """Return approved wall endpoints scaled to a displayed trimmed artwork.

    width/height are the displayed dimensions of the *trimmed artwork*,
    excluding bleed. The source coordinate basis is 5400x5400.
    """
    key = str(board).strip().lower()
    if key not in SUPPORTED_ARTWORK_GEOMETRY:
        raise KeyError(f"No approved artwork wall geometry is available for board: {board}")
    if int(width) <= 0 or int(height) <= 0:
        raise ValueError("Artwork width and height must be positive.")
    data = json.loads((GEOMETRY_DIR / SUPPORTED_ARTWORK_GEOMETRY[key]).read_text(encoding="utf-8"))
    sx = int(width) / float(data["calibration"]["trimmed_artwork_px"][0])
    sy = int(height) / float(data["calibration"]["trimmed_artwork_px"][1])
    walls = []
    for wall in data["walls"]:
        segments = []
        for segment in wall["segments"]:
            points = segment["endpoints_trimmed_5400px"]
            segments.append({
                "between": segment["between"],
                "start": [round(points[0][0] * sx, 4), round(points[0][1] * sy, 4)],
                "end": [round(points[1][0] * sx, 4), round(points[1][1] * sy, 4)],
            })
        walls.append({"wall_number": wall["wall_number"], "segments": segments})
    return {
        "board": data["board"],
        "artwork": data["artwork"],
        "approval_status": data["approval_status"],
        "coordinate_layer": data["coordinate_layer"],
        "source_dimensions": data["calibration"]["trimmed_artwork_px"],
        "display_dimensions": [int(width), int(height)],
        "scale": [sx, sy],
        "walls": walls,
        "barrels_preserved": data["barrels_preserved"],
    }
