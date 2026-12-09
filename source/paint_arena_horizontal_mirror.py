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
    """Return presentation-only obstacle transform; never transform starts or unit positions."""
    key = str(board).strip().lower()
    id_to_pos = {c["id"]: [int(c["q"]), int(c["r"])] for c in board_cells}
    if key == "bloom":
        mapping = load_horizontal_mirror_mapping("bloom")
        return build_horizontal_mirror_coordinate_map(board_cells, mapping)
    if key == "whirl":
        # Axial-coordinate transform for a 60-degree clockwise rotation.
        out = {}
        pos_to_id = {tuple(pos): cid for cid, pos in id_to_pos.items()}
        for cid, (q, r) in id_to_pos.items():
            rotated = (-r, q + r)
            if rotated not in pos_to_id:
                raise ValueError(f"Whirl 60-degree rotation leaves board at {cid}: {rotated}")
            out[f"{q},{r}"] = list(rotated)
        return out
    return {}
