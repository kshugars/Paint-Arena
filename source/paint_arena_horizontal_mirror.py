"""Legacy axial transform helpers for geometry migration and regression tests.

Runtime rendering and gameplay must consume canonical feature coordinates directly
from the board setup JSON; do not apply these maps as display-only transforms.
"""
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
    """Map gameplay axial-coordinate keys to horizontally mirrored artwork coordinates."""
    id_to_pos = {cell["id"]: [int(cell["q"]), int(cell["r"])] for cell in board_cells}
    cell_map = mapping["cell_id_mirror_map"]
    if set(cell_map) != set(id_to_pos) or set(cell_map.values()) != set(id_to_pos):
        raise ValueError("Mirror map does not match the board's cell IDs")
    return {f"{q},{r}": id_to_pos[cell_map[cell_id]] for cell_id, (q, r) in id_to_pos.items()}


def rotate_axial(q: int, r: int, direction: str) -> tuple[int, int]:
    """Rotate axial coordinates by one 60-degree step."""
    if direction == "cw":
        return -r, q + r
    if direction == "ccw":
        return q + r, -q
    raise ValueError(f"Unknown rotation direction: {direction}")


def _rotation_map(board_cells: list[dict], direction: str) -> dict[str, list[int]]:
    coords = {(int(c["q"]), int(c["r"])) for c in board_cells}
    result = {}
    for q, r in coords:
        target = rotate_axial(q, r, direction)
        if target not in coords:
            raise ValueError(f"{direction} rotation maps {(q, r)} outside board geometry")
        result[f"{q},{r}"] = [target[0], target[1]]
    return result


def _compose(first: dict[str, list[int]], second: dict[str, list[int]]) -> dict[str, list[int]]:
    """Apply first transform, then second transform."""
    return {key: second.get(f"{pos[0]},{pos[1]}", pos) for key, pos in first.items()}


def build_obstacle_coordinate_map(board: str, board_cells: list[dict]) -> dict[str, list[int]]:
    """Return the historical board transform for migration/audit use only.

    Bloom: approved horizontal reflection.
    Whirl: current approved horizontal reflection, then 60 degrees clockwise.
    Tree/Funnel/Spark: 60 degrees counterclockwise.
    """
    key = str(board).strip().lower()
    if key == "bloom":
        mirror = load_horizontal_mirror_mapping(key)
        return build_horizontal_mirror_coordinate_map(board_cells, mirror)
    if key == "whirl":
        mirror = load_horizontal_mirror_mapping(key)
        current = build_horizontal_mirror_coordinate_map(board_cells, mirror)
        return _compose(current, _rotation_map(board_cells, "cw"))
    if key in {"tree", "funnel", "spark"}:
        return _rotation_map(board_cells, "ccw")
    return {}


def build_starting_coordinate_map(board: str, board_cells: list[dict]) -> dict[str, list[int]]:
    """Historical Tree/Funnel/Spark start transform; do not use at runtime."""
    if str(board).strip().lower() in {"tree", "funnel", "spark"}:
        return _rotation_map(board_cells, "ccw")
    return {}


def transform_perimeter_edge_index(board: str, edge_index: int) -> int:
    """Transform perimeter-edge index alongside its cell coordinate."""
    key = str(board).strip().lower()
    edge = int(edge_index) % 6
    if key == "whirl":
        edge = (3 - edge) % 6  # existing left/right mirror
        edge = (edge + 1) % 6  # then 60 degrees clockwise
    elif key in {"tree", "funnel", "spark"}:
        edge = (edge - 1) % 6  # 60 degrees counterclockwise
    return edge


def mirror_perimeter_edge_index(edge_index: int) -> int:
    """Backward-compatible helper for the original horizontal reflection."""
    return (3 - int(edge_index)) % 6
