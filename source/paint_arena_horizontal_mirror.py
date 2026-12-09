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


def build_horizontal_mirror_coordinate_map(board_cells: list[dict], mapping: dict) -> dict[str, list[int]]:
    """Map gameplay axial-coordinate keys to mirrored artwork axial coordinates.

    This is a presentation-only transform. It does not mutate board setup data.
    """
    id_to_pos = {
        cell["id"]: [int(cell["q"]), int(cell["r"])]
        for cell in board_cells
    }
    cell_map = mapping["cell_id_mirror_map"]
    if set(cell_map) != set(id_to_pos) or set(cell_map.values()) != set(id_to_pos):
        raise ValueError("Mirror map does not match the board's cell IDs")
    return {
        f"{q},{r}": id_to_pos[cell_map[cell_id]]
        for cell_id, (q, r) in id_to_pos.items()
    }


def build_obstacle_coordinate_map(board: str, board_cells: list[dict]) -> dict[str, list[int]]:
    """Return presentation-only obstacle transform; never transform starts or unit positions.

    Bloom retains its approved horizontal reflection. Whirl now uses the same
    left/right reflection (replacing the previous 60-degree rotation).
    """
    key = str(board).strip().lower()
    if key not in {"bloom", "whirl"}:
        return {}
    mapping = load_horizontal_mirror_mapping(key)
    return build_horizontal_mirror_coordinate_map(board_cells, mapping)


def mirror_perimeter_edge_index(edge_index: int) -> int:
    """Reflect a perimeter edge across the vertical artwork axis."""
    return (3 - int(edge_index)) % 6
