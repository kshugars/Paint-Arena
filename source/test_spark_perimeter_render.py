"""Spark perimeter wall visual alignment regression test.

Only the live gameplay renderer compensates for the edge-index convention;
setup data, selection-screen preview, and engine collision remain unchanged.
"""
from pathlib import Path
import json
import re

HERE = Path(__file__).resolve().parent

def test_spark_has_three_perimeter_segments_and_live_renderer_offsets_only_spark():
    data = json.loads((HERE / "spark_board_setup_v1.json").read_text())
    assert [(x["cell"], x["edge_index"]) for x in data["perimeter_walls"]] == [
        ("H062", 3), ("H080", 5), ("H107", 1)
    ]
    source = (HERE / "paint_arena_web_ui_v1.py").read_text()
    assert "if(boardKey==='spark')edge=(edge+3)%6" in source
    # The setup/selection preview renderer intentionally keeps the stored edge index.
    preview = source[source.index("function renderSetupPreview"):source.index("function ", source.index("function renderSetupPreview") + 10)] if "function renderSetupPreview" in source else source[:source.index("function renderBoard")]
    assert "edge=(edge+3)%6" not in preview
    # Live overlays use flat-top (artwork-aligned) vertices; setup preview stays unchanged.
    live = source[source.index("function renderBoard"): ]
    assert "Math.cos(Math.PI/3*i-Math.PI/6)" not in live
    assert "Math.sin(Math.PI/3*i-Math.PI/6)" not in live
    assert "ang=i=>Math.PI/3*i;" in live
    # Engine setup remains sourced from the unchanged canonical JSON.
    assert "perimeter_walls=layout.perimeter_walls" in source
