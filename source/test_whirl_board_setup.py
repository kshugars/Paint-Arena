"""Regression tests for the user-defined Whirl board setup."""
import json
from pathlib import Path
import paint_arena_sim_v16 as sim

HERE = Path(__file__).resolve().parent
KEEP = json.loads((HERE / "keep_board_setup_v14.json").read_text(encoding="utf-8"))
WHIRL = json.loads((HERE / "whirl_board_setup_v1.json").read_text(encoding="utf-8"))


def rotate_axial(pos):
    q, r = pos
    return (-q-r, q)


def rotate_edge(edge):
    return tuple(sorted((rotate_axial(tuple(edge[0])), rotate_axial(tuple(edge[1])))))


def test_whirl_inventory_and_shared_board():
    layout = sim.load_keep_layout_json(str(HERE / "whirl_board_setup_v1.json"))
    keep = sim.load_keep_layout_json(str(HERE / "keep_board_setup_v14.json"))
    assert len(layout.cells) == len(keep.cells) == 115
    assert layout.cells == keep.cells
    assert layout.starting_spaces == keep.starting_spaces
    assert layout.scoring_colors == keep.scoring_colors
    assert len(layout.barrels) == 12
    assert len(layout.walls) == 27
    assert layout.validate() == []
    assert WHIRL["counts"]["z_walls"] == 6
    assert WHIRL["counts"]["backwards_z_walls"] == 3
    assert len(WHIRL["walls"]) == 9
    assert sum(1 for w in WHIRL["walls"] if w["wall_type"] == "z") == 6
    assert sum(1 for w in WHIRL["walls"] if w["wall_type"] == "backwards_z") == 3
    assert all(len(w["edge_ids"]) == 3 for w in WHIRL["walls"])


def test_threefold_rotational_symmetry():
    id_to_coord = {c["id"]: (c["q"], c["r"]) for c in WHIRL["cells"]}
    coord_to_id = {v: k for k, v in id_to_coord.items()}
    def rotate_id(space_id):
        return coord_to_id[rotate_axial(id_to_coord[space_id])]

    barrels = set(WHIRL["barrels"])
    assert {rotate_id(x) for x in barrels} == barrels
    assert {rotate_id(rotate_id(x)) for x in barrels} == barrels

    edges = {tuple(sorted((id_to_coord[a], id_to_coord[b])))
             for wall in WHIRL["walls"] for a, b in wall["edge_ids"]}
    assert {rotate_edge(e) for e in edges} == edges
    assert {rotate_edge(rotate_edge(e)) for e in edges} == edges


def test_no_duplicate_edges_and_exact_rotation_expansion():
    all_edges = [tuple(sorted(edge)) for wall in WHIRL["walls"] for edge in wall["edge_ids"]]
    assert len(all_edges) == 27
    assert len(set(all_edges)) == 27
    assert len(set(WHIRL["barrels"])) == 12
    assert len({(w["wall_type"], w["seed_pattern"], w["rotation"]) for w in WHIRL["walls"]}) == 9


def test_three_player_engine_initialization_and_ui_option():
    import random
    import paint_arena_web_ui_v1 as ui
    layout = ui.h.SIM.load_keep_layout_json(str(ui.HERE / "whirl_board_setup_v1.json"))
    board = ui.h.SIM.HexBoard(cells=layout.cells, walls=layout.walls,
                             barrels=layout.barrels,
                             scoring_colors=layout.scoring_colors,
                             starting_spaces=layout.starting_spaces)
    players = []
    for color in ("red", "blue", "orange"):
        starts = sorted(board.starting_spaces[color])
        units = [ui.h.SIM.Unit(color.title(), i + 1, starts[i]) for i in range(5)]
        players.append(ui.h.SIM.Player(color.title(), color, energy=5,
                                      kill_track=0, respawn_track=32,
                                      ability_track=0, units=units))
    game = ui.h.ENGINE.PaintArenaGame(board, players, rng=random.Random(20261207))
    assert len(game.players) == 3
    assert len(game.board.cells) == 115
    assert len(game.board.barrels) == 12
    assert len(game.board.walls) == 27
    assert '<option value="whirl">Whirl (recommended 3 players)</option>' in ui.HTML
    assert "'whirl':'whirl_board_setup_v1.json'" in Path(ui.__file__).read_text(encoding="utf-8")


if __name__ == "__main__":
    test_whirl_inventory_and_shared_board()
    test_threefold_rotational_symmetry()
    test_no_duplicate_edges_and_exact_rotation_expansion()
    test_three_player_engine_initialization_and_ui_option()
    print("Whirl board setup: 4/4 tests passed")
