"""Regression tests for Hard AI invariance to player-list permutations."""
from types import SimpleNamespace
import unittest

import paint_arena_hard_ai as hard_ai


def make_game(order):
    players_by_color = {}
    for color in ("blue", "green", "red"):
        unit = SimpleNamespace(
            number=1, alive=True, position=(1, -2), ability=None
        )
        players_by_color[color] = SimpleNamespace(
            name=color, color=color, units=[unit], respawn_ready=[],
            energy=20, kill_track=4, respawn_track=8, ability_track=2,
            points=7,
        )
    players = [players_by_color[color] for color in order]
    by_name = {p.name: p for p in players}
    slots = {
        1: SimpleNamespace(number=1, bidder="green", bid_value=3, cards=["RUN"]),
        2: SimpleNamespace(number=2, bidder="blue", bid_value=5, cards=["SHOOT"]),
        3: SimpleNamespace(number=3, bidder="red", bid_value=1, cards=["FLAG"]),
    }
    return SimpleNamespace(
        players=players, by_name=by_name, bid_slots=slots,
        bid_cards={c: [c.upper()] for c in players_by_color},
        round_index=4, first_player_index=order.index("green"),
        action_cursor={c: 1 for c in players_by_color},
        plans={
            c: [SimpleNamespace(card="WALK", unit_number=1)]
            for c in players_by_color
        },
    )


class PlayerOrderInvariantTests(unittest.TestCase):
    def test_game_signature_ignores_player_list_permutation(self):
        a = make_game(["blue", "green", "red"])
        b = make_game(["red", "blue", "green"])
        self.assertEqual(
            hard_ai._stable_game_signature(a),
            hard_ai._stable_game_signature(b),
        )

    def test_progress_signature_ignores_player_list_permutation(self):
        a = make_game(["blue", "green", "red"])
        b = make_game(["red", "blue", "green"])
        self.assertEqual(
            hard_ai._stable_progress_signature(a),
            hard_ai._stable_progress_signature(b),
        )

    def test_unit_key_uses_color_and_local_unit_number(self):
        ctx_a = SimpleNamespace(colors=["blue", "green", "red"],
                                owner=[0, 1, 2], upp=1)
        ctx_b = SimpleNamespace(colors=["red", "blue", "green"],
                                owner=[0, 1, 2], upp=1)
        self.assertEqual(hard_ai._stable_unit_key(ctx_a, 1),
                         hard_ai._stable_unit_key(ctx_b, 2))


if __name__ == "__main__":
    unittest.main()
