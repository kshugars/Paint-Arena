"""Paint Arena AI v2.8: calibrated bidding with configurable risk penalty.

v2.8 preserves v2.7's calibrated opponent-challenge probabilities and exposes
an explicit risk-penalty setting. The default remains 1.0 because the small
matched experiments did not establish a better alternative. No game rules or
engine mechanics are changed.
"""
from __future__ import annotations
import paint_arena_competitive_v27 as calibrated

v26 = calibrated.v26
DEFAULT_RISK_PENALTY = 1.0


def set_risk_penalty(value: float) -> float:
    """Set how strongly predicted challenge risk affects bid utility.

    0.0 ignores the model's expected challenge/rebid costs; 1.0 applies the
    full estimated costs; values between scale those costs proportionally.
    This changes AI decision-making only, not auction rules or probabilities.
    """
    value = float(value)
    if value < 0.0 or value > 1.0:
        raise ValueError("risk penalty must be between 0.0 and 1.0")
    v26.RISK_PENALTY = value
    return value


def get_risk_penalty() -> float:
    return float(v26.RISK_PENALTY)


def play_game(*args, **kwargs):
    return calibrated.play_game(*args, **kwargs)

# Keep the calibrated v2.7 policy as the default configuration.
set_risk_penalty(DEFAULT_RISK_PENALTY)
