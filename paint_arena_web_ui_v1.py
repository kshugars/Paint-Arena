"""Local browser UI for Paint Arena v2.2.95 symbol size refinement. Uses canonical six-board gameplay/artwork geometry."""
from __future__ import annotations
import argparse, json, random, sys, threading, time, contextlib, io, webbrowser, uuid, datetime, os, secrets, urllib.request, urllib.error, itertools, re
from collections import Counter
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, quote
import urllib.parse

TEAM_DISPLAY_NAMES = {'yellow': 'Tan', 'orange': 'Brown'}
def team_display_name(color):
    key = str(color or '').lower()
    return TEAM_DISPLAY_NAMES.get(key, str(color or 'Team'))


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import paint_arena_human_playtest_v1 as h
import paint_arena_external_agent_ledger as ledger_module
import paint_arena_hard_ai as hard_ai_module

LEDGER_PERSONALITY_LABELS = {
    'ledger_normal': 'Medium Baseline',
    'ledger_rusher': 'Medium Rusher',
    'ledger_turtle': 'Medium Turtle',
    'ledger_banker': 'Medium Banker',
    'ledger_zone_holder': 'Medium Zone Holder',
    'ledger_demolitionist': 'Medium Demolitionist',
}
EXTERNAL_AGENT_LABELS = dict(LEDGER_PERSONALITY_LABELS)
HARD_PERSONALITY_LABELS = {'hard_normal':'Hard Tactician','hard_rusher':'Hard Executioner','hard_turtle':'Hard Fortress','hard_banker':'Hard Conservator','hard_zone_holder':'Hard Sentinel','hard_demolitionist':'Hard Blastmaster'}
# Legacy benchmark label retained for compatibility with older integration checks: Ledger (Claude).

class LedgerPersonalityAgent:
    def __init__(self, personality):
        self.personality = personality
        self.bid_fn, self.plan_fn = ledger_module.make_agent_functions(personality)

    def choose_bid_for_player(self, game, player):
        return self.bid_fn(game, player)

    def plan_actions_for_player(self, game, player):
        return self.plan_fn(game, player)


def make_hard_search_agent(personality):
    return hard_ai_module.GuardedAgent(hard_ai_module.HardAgent(personality), LedgerPersonalityAgent(personality))

HTML=r'''<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Paint Arena Playtest</title><link rel="icon" type="image/webp" href="/assets/startplayer.webp"><link rel="apple-touch-icon" href="/assets/startplayer.webp">
<style>
:root{--bg:#101018;--panel:#1b1b29;--panel2:#252438;--line:#655b80;--text:#f4f1fa;--muted:#c0bacf;--accent:#f28c28}
*{box-sizing:border-box}html,body{overflow-anchor:none}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.45 system-ui,Segoe UI,Arial}header{display:flex;justify-content:space-between;align-items:center;padding:14px 20px;background:#151d27;border-bottom:1px solid var(--line)}h1{font-size:20px;margin:0}small,.muted{color:var(--muted)}main{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:14px;padding:14px;max-width:1880px;margin:auto}.maincolumn{display:flex;flex-direction:column;gap:12px;min-width:0}.panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:13px;min-width:0}.boardpanel{min-height:0}.phaseboardpanel{min-width:0;overflow:visible}.phaseboardpanel.hidden{display:none}#planboardpanel{margin-top:190px;padding:18px 18px 20px}.planboard-panel{display:block!important}.planboard-panel-head{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px}.planboard-panel-head h2{margin:0}.planboard-content.hidden{display:none}#planboardview{width:76%;margin:0 auto;overflow:visible}.boardhead{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}.boardwrap{overflow-anchor:none;scroll-margin-top:8px;background:#111923;border-radius:9px;overflow:hidden;min-height:620px;display:flex;align-items:center;justify-content:center}svg{width:100%;height:auto;max-height:88vh}.hex{fill:#253341;stroke:#506174;stroke-width:1.1}.artwork-board .hex{fill:transparent;stroke:transparent}.artwork-board .hex.scoring-red,.artwork-board .hex.scoring-blue,.artwork-board .hex.scoring-green,.artwork-board .hex.scoring-yellow,.artwork-board .hex.barrel{fill:transparent;stroke:transparent}.hex.scoring-red{fill:#74413f}.hex.scoring-blue{fill:#365b83}.hex.scoring-green{fill:#426c53}.hex.scoring-yellow{fill:#79683b}.hex.barrel{fill:#9b6935;stroke:#e0b16a;stroke-width:2}.hex.wall{stroke:#e5e9ef;stroke-width:3}.wallline{stroke:#e5e9ef;stroke-width:20;stroke-linecap:round;pointer-events:none}.hex.valid{stroke:#f4d17e;stroke-width:3;cursor:pointer;filter:drop-shadow(0 0 5px #f4d17e)}.hex.valid:hover{fill:#8a7445}.artwork-board .hex.valid{fill:#fff0a65c!important;stroke:#ffffff!important;stroke-width:7!important;filter:drop-shadow(0 0 7px #fff0a6);cursor:pointer}.artwork-board .hex.valid:hover{fill:#ffffff!important}.artwork-board .hex.respawn-valid{fill:#00e5ff72!important;stroke:#ffffff!important;stroke-width:8!important;filter:drop-shadow(0 0 8px #00e5ff) drop-shadow(0 0 3px #fff);cursor:pointer}.artwork-board .hex.respawn-valid:hover{fill:#ffffff!important;stroke:#00e5ff!important}.destlabel{font-size:10px;fill:#fff;text-anchor:middle;pointer-events:none;font-weight:700}.unit{stroke:#10151d;stroke-width:2}.unitlabel{font-size:23px;font-weight:900;fill:#fff;text-anchor:middle;dominant-baseline:central;pointer-events:none}.actionline{stroke:#fff;stroke-width:5;stroke-linecap:round;stroke-dasharray:10 7;filter:drop-shadow(0 0 5px #111);pointer-events:none}.actionlabel{font-size:18px;font-weight:900;fill:#fff;stroke:#111;stroke-width:4;paint-order:stroke;text-anchor:middle;pointer-events:none}.actionlabel.misstext,.grenadeoutcome.misstext{fill:#ff3434}.actionlabel.blockedtext,.grenadeoutcome.blockedtext{fill:#3b82f6}.actionlabel.hittext,.grenadeoutcome.hittext{fill:#65e39a}.plan-intro{display:flex;flex-direction:column;gap:5px;margin-bottom:12px}.plan-intro span{font-size:12px;color:var(--muted)}.plan-section-title{font-weight:800;font-size:12px;text-transform:uppercase;letter-spacing:.06em;margin:12px 0 7px}.plan-card-hand{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:7px}.plan-card{border:1px solid var(--line);background:#263445;border-radius:9px;padding:9px;display:flex;flex-direction:column;gap:5px;font-size:11px}.plan-card span{color:var(--muted)}.plan-card.depleted{opacity:.35}.plan-unit-strip{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}.plan-unit{display:flex;flex-direction:column;gap:3px;align-items:flex-start;border:1px solid var(--line);border-radius:8px;padding:8px;background:#1d2b3a;color:var(--text);cursor:pointer}.plan-unit span{font-size:10px;color:var(--muted)}.plan-unit.full{opacity:.5}.plan-action-slots{display:flex;flex-direction:column;gap:7px}.plan-action{border:1px solid var(--line);border-radius:9px;padding:9px;background:#1b2836;cursor:pointer}.plan-action.active{border:2px solid #67d8bb;background:#203b3a}.plan-action-head{display:flex;justify-content:space-between;font-size:12px;margin-bottom:7px}.plan-action-head span{color:var(--muted)}.plan-action-controls{display:grid;grid-template-columns:1fr 1fr;gap:7px}.plan-action-controls select{min-width:0;width:100%}@media(max-width:620px){.plan-unit-strip{grid-template-columns:repeat(2,minmax(0,1fr))}.plan-action-controls{grid-template-columns:1fr}}/* Turn marker strokes scale with the board SVG, like wall thickness. */.abilityring{fill:none;stroke-width:14;pointer-events:none;filter:drop-shadow(0 0 3px #111)}.unit-motion{transform-origin:0 0}.shot-particle{stroke:#111923;stroke-width:2;filter:drop-shadow(0 0 4px #fff)}.target-marker{pointer-events:none;filter:drop-shadow(0 0 4px #fff)}.shot-candidate-ring{fill:#8b5cf622;stroke:#ffffff;stroke-width:7;stroke-dasharray:12 8;filter:drop-shadow(0 0 5px #8b5cf6);pointer-events:none}.grenadeoutcome{font-size:13px;font-weight:1000;fill:#fff;stroke:#10151d;stroke-width:4;paint-order:stroke;text-anchor:middle;pointer-events:none}.side{display:flex;flex-direction:column;gap:12px}.execution-card-panel{text-align:center}.execution-card-stack{display:flex;flex-direction:column;align-items:center;gap:8px}.execution-card-stack img:first-child{width:84px;height:84px;object-fit:contain}.execution-card-stack img:last-child{width:180px;max-width:100%;height:auto;object-fit:contain;border-radius:8px;box-shadow:0 4px 14px #0008}.players{display:grid;grid-template-columns:1fr 1fr;gap:8px}.player{background:var(--panel2);border-radius:8px;padding:9px;border-left:4px solid #888}.player strong{display:block}.connection-status{display:inline-flex;align-items:center;gap:5px;margin:4px 0 2px;font-size:11px;font-weight:700}.connection-status i{display:inline-block;width:7px;height:7px;border-radius:50%;background:#89919b}.connection-status.online{color:#42bd83}.connection-status.online i{background:#42bd83;box-shadow:0 0 5px #42bd8366}.connection-status.offline{color:#e18a77}.connection-status.offline i{background:#e18a77}.player .stats{color:var(--muted);font-size:12px}.player.you{outline:1px solid var(--accent)}h2{font-size:15px;margin:0 0 10px}.prompt{border-color:#8b5cf6;background:#211d31}.prompt h2{color:#f5a34b}.promptbody{display:grid;gap:9px}.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.field{display:grid;gap:4px}label{color:var(--muted);font-size:12px}select,input,button{font:inherit;color:var(--text);background:#191827;border:1px solid #74689b;border-radius:7px;padding:8px}button{cursor:pointer;background:#302b49;border-color:#74689b}button.primary{background:#e77d24;border-color:#ffb15e;color:#fff}button:disabled{opacity:.45;cursor:not-allowed}.choice{display:flex;justify-content:space-between;align-items:center;background:#253341;padding:8px;border-radius:7px;gap:8px}.choice button{white-space:nowrap}.cardsgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.actionrow{display:grid;grid-template-columns:1fr 1fr;gap:8px}.log{max-height:210px;overflow:auto;font-size:12px;color:var(--muted)}.log div{padding:4px 0;border-bottom:1px solid #2b3744}.statusline{color:var(--muted)}.pill{padding:3px 7px;border-radius:99px;background:#2b3948;font-size:11px}.instructions{color:var(--muted);font-size:12px;margin-top:8px}.hidden{display:none}.unitlist{display:grid;gap:5px}.unititem{display:flex;justify-content:space-between;padding:6px;background:#253341;border-radius:6px;font-size:12px}
@media(max-width:950px){main{grid-template-columns:1fr}.boardwrap{min-height:440px}.boardpanel{min-height:400px}.side{display:grid;grid-template-columns:1fr 1fr}.side .wide{grid-column:1/-1}}@media(max-width:600px){main{padding:8px}.side{display:flex}.boardwrap{min-height:360px}header{padding:10px}}
.setup-arena{position:relative;min-height:700px;border:1px solid #655b80;border-radius:12px;background:#14131f;overflow:hidden;margin-top:10px}
#setuppreview{position:absolute;left:50%;top:43%;transform:translate(-50%,-50%);width:44%;height:62%;max-height:450px;overflow:visible}
.setup-seats{position:absolute;inset:0;pointer-events:none}
.setup-seat{position:absolute;width:23%;min-height:150px;transform:translate(-50%,-50%);padding:8px;background:#252438;border:1px solid #655b80;border-left:5px solid #888;border-radius:10px;display:grid;grid-template-columns:42px 1fr;gap:5px 8px;pointer-events:auto;box-shadow:0 4px 14px #0006}
.setup-seat:nth-child(1){left:13%!important;top:18%!important}.setup-seat:nth-child(2){left:13%!important;top:50%!important}.setup-seat:nth-child(3){left:13%!important;top:82%!important}.setup-seat:nth-child(4){left:87%!important;top:18%!important}.setup-seat:nth-child(5){left:87%!important;top:50%!important}.setup-seat:nth-child(6){left:87%!important;top:82%!important}.setup-seat .team-logo{width:40px;height:40px;object-fit:contain;grid-row:span 2}.setup-seat strong{grid-column:2;align-self:center}.setup-seat .field{grid-column:1/-1}
.setup-seat strong{grid-column:1/-1;font-size:12px;line-height:1.1}
.setup-seat .field{gap:2px}.setup-seat label{font-size:10px}.setup-seat select{font-size:11px;padding:4px;min-width:0;width:100%}.setup-seat option[value="random"]{font-style:italic}
@media(max-width:850px){.setup-arena{min-height:760px}#setuppreview{width:54%;height:50%;top:50%}.setup-seat{width:29%;min-height:120px}.setup-seat:nth-child(1){left:16%!important;top:18%!important}.setup-seat:nth-child(2){left:16%!important;top:50%!important}.setup-seat:nth-child(3){left:16%!important;top:82%!important}.setup-seat:nth-child(4){left:84%!important;top:18%!important}.setup-seat:nth-child(5){left:84%!important;top:50%!important}.setup-seat:nth-child(6){left:84%!important;top:82%!important}} 
.setup-board-nav{justify-content:center;gap:12px;margin:8px 0 12px}.setup-board-nav strong{min-width:110px;text-align:center;letter-spacing:.12em;color:#f4a24a}.setup-board-nav button,.setup-stepper button{background:#302b49;border-color:#8b5cf6;color:#fff;font-size:18px}.setup-combination-controls{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;margin:15px auto 6px}.setup-control-mode{display:grid;gap:5px;justify-items:center;margin-top:4px}.setup-control-mode>span{font-size:10px;font-weight:800;letter-spacing:.1em;color:#bcb4d0}.setup-control-mode .segmented-control{display:flex;gap:0}.setup-stepper{display:flex;align-items:center;gap:12px;background:#252438;border:1px solid #655b80;border-radius:12px;padding:9px 14px;width:min(390px,96%);justify-content:space-between}.setup-stepper div{text-align:center;display:grid;gap:2px}.setup-stepper small{font-size:10px;color:#bcb4d0;letter-spacing:.1em}.setup-stepper strong{color:#f5a34b}


.bidboard-panel{display:block!important}.bidboard-panel .bidboard-panel-head{display:flex;align-items:center;justify-content:space-between;gap:10px}.bidboard-panel .bidboard-panel-head h2{margin:0}.bidboard-content.hidden{display:none}.bidboard-panel .bidboard-content{margin-top:10px}.bid-slots{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;align-items:start}
.bid-slot{background:#18232e;border:1px solid #435363;border-radius:10px;padding:10px;min-width:0}
.bid-slot-head{display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:8px}
.bid-slot-title{font-weight:800;font-size:14px}
.bid-capacity{font-size:11px;color:#aab8c5;border:1px solid #526171;border-radius:20px;padding:2px 7px;white-space:nowrap}
.bid-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px}
.bid-cell{position:relative;min-height:47px;border:2px solid #22bd88;border-radius:5px;background:#82e2c3;color:#101719;font-size:20px;font-weight:900;cursor:pointer;padding:3px}
.bid-cell.bid-yellow{background:#e6c77b}
.bid-cell.bid-pink{background:#d78bcb}
.bid-cell.zero{grid-column:2;grid-row:1}
.bid-cell:disabled{opacity:.3;cursor:not-allowed;filter:grayscale(.7)}
.bid-cell.occupied{box-shadow:inset 0 0 0 3px #111827}
.bid-token{display:block;font-size:9px;line-height:1.1;background:#17212b;color:#fff;border-radius:9px;padding:2px 3px;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bid-cards{border-top:1px solid #425263;margin-top:9px;padding-top:8px}
.bid-cards-label{font-size:10px;color:#aab8c5;text-transform:uppercase;letter-spacing:.07em;margin-bottom:5px}
.bid-card-list{display:flex;gap:5px;flex-wrap:wrap}
.bid-card{background:#293746;border:1px solid #68798a;border-radius:5px;padding:6px 7px;font-size:11px;font-weight:700;overflow-wrap:anywhere;flex:1 1 90px;min-width:0}
.bid-hint{font-size:12px;color:#d6c18b;margin:4px 0 10px}
@media(max-width:650px){.bid-slots{grid-template-columns:1fr}.bid-cell{min-height:42px}}

.boardstage{display:grid;grid-template-columns:minmax(0,1fr) 190px;gap:10px;align-items:start;overflow:visible}.planboardview{position:relative;width:100%;aspect-ratio:2999/1199;overflow:visible;background:#111923;border-radius:8px}.planboardview>img.plan-art{position:absolute;inset:0;width:100%;height:100%;object-fit:fill;pointer-events:none}.plan-slot{position:absolute;transform:translate(-50%,-50%);border:2px dashed #fff9;border-radius:7px;background:#ffffff0a;display:flex;align-items:center;justify-content:center;cursor:pointer;overflow:visible}.plan-slot.unit-slot{width:13.8%;height:31%;}.plan-slot.card-slot{width:12.3%;height:48%;border-style:solid;background:#1115}.plan-slot img{width:100%;height:100%;max-width:none;max-height:none;object-fit:fill;pointer-events:none;filter:drop-shadow(0 2px 3px #0009)}.plan-slot.card-slot img{width:100%;height:100%;object-fit:contain;}.plan-slot.empty:after{content:attr(data-label);font-size:clamp(9px,1vw,14px);font-weight:800;color:#fff;text-shadow:0 1px 3px #000}.plan-slot.inactive{opacity:.28;pointer-events:none}.plan-slot.no-chit{opacity:1;border:0;background:transparent}.plan-picker{position:fixed;inset:0;z-index:1000;background:#05090dcc;display:flex;align-items:center;justify-content:center;padding:20px}.plan-picker.hidden{display:none}.plan-picker-dialog{width:min(900px,96vw);max-height:88vh;overflow:auto;background:#1b2430;border:1px solid #66798b;border-radius:14px;padding:16px;box-shadow:0 12px 40px #000b}.plan-picker-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(115px,1fr));gap:10px}.plan-pick{display:flex;flex-direction:column;align-items:center;gap:6px;min-height:120px;background:#263445;border:1px solid #506174;border-radius:8px;padding:8px;color:#fff;cursor:pointer}.plan-pick img{max-width:100%;height:110px;object-fit:contain}.plan-pick small{font-size:11px;color:#c7d2dc;text-align:center}.plan-pick:disabled{opacity:.3;cursor:not-allowed}.plan-picker-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}.plan-picker-head h3{margin:0}.plan-status{font-size:12px;color:#d6c18b;margin:8px 0}.plan-submit{margin-top:10px}@media(max-width:950px){.boardstage{grid-template-columns:minmax(0,1fr) 150px}.phaseboardpanel{overflow-x:auto}}.execution-card-panel{min-width:0;text-align:center;padding:6px 0;background:transparent;border:0}.execution-card-panel h2{font-size:13px}.execution-card-stack{display:flex;flex-direction:column;align-items:center;gap:7px}.execution-card-stack img:first-child{width:100px;height:100px;object-fit:contain}.execution-card-stack img:last-child{width:100%;height:auto;object-fit:contain;border-radius:5px}.boardwrap.bidding{display:block;min-height:0;overflow:visible;background:transparent}.bidboardview{width:100%;overflow:visible}.bidboards-row{display:flex;align-items:flex-start;width:100%;gap:0;overflow:visible}.bid-board{position:relative;width:50%;flex:1 1 50%;aspect-ratio:2999/1199;overflow:visible}.bid-board.single{width:100%;flex-basis:100%}.bid-board>img.board-art{position:absolute;inset:0;width:100%;height:100%;object-fit:fill;pointer-events:none}.bid-cell-hit{position:absolute;z-index:3;transform:translate(-50%,-50%);width:4.7%;height:11.8%;border:1px solid #1118;border-radius:3px;background:#ffffff08;padding:0;display:flex;align-items:center;justify-content:center;color:transparent;overflow:visible}.bid-cell-hit:disabled{cursor:default;opacity:1}.bid-cell-hit:not(:disabled):hover{outline:3px solid #fff;filter:brightness(1.2)}.bid-cell-hit img{width:76%;height:76%;object-fit:contain;filter:drop-shadow(0 1px 2px #111)}.bid-card-stack{position:absolute;z-index:4;top:78%;transform:translateX(-50%);width:22%;height:auto;display:flex;flex-direction:column;align-items:center;overflow:visible;pointer-events:none}.bid-card-stack img{width:100%;height:auto;max-height:none;object-fit:contain;border-radius:3px;box-shadow:0 2px 6px #0009;margin-top:-55%;}.bid-card-stack img:first-child{margin-top:0}.bid-card-stack .empty-slot{font-size:10px;color:#333;background:#ffffffbb;padding:3px 6px;border-radius:4px}.bid-board-label{display:none}.bid-hint-board{font-size:12px;color:#d6c18b;margin:6px 0}.bidboardview .bid-cell-hit.selected{background:#ffffff28;outline:2px solid #fff}.bidboardview .bid-cell-hit.selected img{width:90%;height:90%}@media(max-width:950px){main{grid-template-columns:1fr}.boardstage{grid-template-columns:minmax(0,1fr) 150px}.execution-card-panel{display:flex;align-items:center;justify-content:center;gap:10px}.execution-card-stack{flex-direction:column}.execution-card-stack img:first-child{width:70px;height:70px}.execution-card-stack img:last-child{width:110px}}header{background:#171523;border-bottom:1px solid #18a6a6}
body{background:#11101a}
.panel{background:#1d1a2b;border-color:#625779}
.boardwrap{background:#171523}
.player{background:#29243a}
.choice,.unititem{background:#2b263d}
.log div{border-bottom-color:#403751}
.statusline,.instructions{color:#c5bfd3}
button{background:#302b49;border-color:#786a9e}
button:hover{border-color:#f28c28}
button.primary{background:#e77d24;border-color:#ffb15e;color:#fff}
.prompt{background:#211d31;border-color:#8b5cf6}
.prompt h2{color:#f5a34b}
.pill{background:#34304b;color:#f6f2ff}


/* v2.2.52: compact setup, light UI surfaces, and clearer game layout */
:root{--bg:#f4f5f7;--panel:#fff;--panel2:#f5f7fa;--line:#d8dce3;--text:#222936;--muted:#626d7b;--accent:#e9822b}
html,body{background:#f4f5f7!important;color:#222936!important}
header{background:#fff!important;color:#222936!important;border-bottom:2px solid #e9822b!important;box-shadow:0 2px 8px #202a3810}
.panel{background:#fff!important;border:1px solid #d9dee6!important;box-shadow:0 2px 8px #202a380b}
.boardpanel{padding:6px!important}
.boardwrap{background:#fff!important;min-height:0!important;aspect-ratio:1/1;width:100%;border-radius:7px}
.boardwrap svg{width:100%;height:100%;max-height:86vh}
.setup-arena{background:#fff!important;border:1px solid #e0e4ea!important;min-height:590px;margin-top:8px}
#setuppreview{top:47%!important;width:43%!important;height:60%!important}
.setup-seat{width:22%!important;min-height:0!important;padding:7px!important;gap:5px!important;grid-template-columns:1fr!important;background:#fff!important;border:1px solid #d9dee6!important;border-top:4px solid var(--team)!important;border-radius:9px!important;box-shadow:0 2px 8px #25324718!important}
.setup-seat:nth-child(1){left:13%!important;top:19%!important}.setup-seat:nth-child(2){left:13%!important;top:50%!important}.setup-seat:nth-child(3){left:13%!important;top:81%!important}
.setup-seat:nth-child(4){left:87%!important;top:19%!important}.setup-seat:nth-child(5){left:87%!important;top:50%!important}.setup-seat:nth-child(6){left:87%!important;top:81%!important}
.setup-seat .team-banner{grid-column:1/-1;width:calc(100% + 14px);height:42px;margin:-7px -7px 3px;object-fit:cover;display:block;border-radius:7px 7px 0 0}
.seat-switches{grid-column:1!important;display:flex;align-items:center;justify-content:space-around;gap:4px;margin:0 0 2px}
.switch-label{display:flex;align-items:center;gap:3px;font-size:10px;color:#4e5968;cursor:pointer;white-space:nowrap}
.switch-label input{position:absolute;opacity:0;width:1px;height:1px}
.switch{position:relative;width:27px;height:15px;border-radius:20px;background:#c7ced8;display:inline-block;transition:background .15s}
.switch:after{content:"";position:absolute;left:2px;top:2px;width:11px;height:11px;border-radius:50%;background:#fff;box-shadow:0 1px 2px #0003;transition:transform .15s}
.switch-label input:checked+.switch{background:#159d9b}.switch-label input:checked+.switch:after{transform:translateX(12px)}
.switch-label input:focus-visible+.switch{outline:2px solid #8b5cf6;outline-offset:2px}.switch-label input:disabled+.switch{opacity:.35}
.profile-field{grid-column:1/-1!important;margin-top:0!important}.profile-field select{width:100%;min-width:0;font-size:11px;padding:5px 6px;background:#fff;color:#293342;border:1px solid #cbd3de}
.setup-board-nav{position:absolute;z-index:6;left:50%;top:8px;transform:translateX(-50%);justify-content:center;gap:12px;margin:0!important;white-space:nowrap}
.setup-board-nav strong{min-width:110px;text-align:center;letter-spacing:.12em;color:#303846!important;font-size:20px!important;font-weight:900!important}
.setup-board-nav button,.setup-stepper button{background:transparent!important;border:0!important;color:#169c9a!important;font-size:27px!important;font-weight:900!important;padding:2px 6px!important}
.setup-combination-controls{position:absolute!important;left:50%;bottom:8px;transform:translateX(-50%);width:42%;margin:0!important;gap:3px!important;z-index:4;display:flex;flex-direction:column;align-items:center;justify-content:center}
.setup-stepper{width:100%!important;display:flex!important;align-items:center!important;justify-content:space-between!important;gap:8px!important;padding:0!important;background:transparent!important;border:0!important;border-radius:0!important}
.setup-stepper strong{font-size:13px;color:#303846!important;text-align:center;display:flex;align-items:center;justify-content:center;gap:5px;min-height:25px}
.combo-stepper strong img{width:36px;height:36px;object-fit:contain}
.setup-footer{display:flex!important;flex-direction:column!important;align-items:center!important;justify-content:center!important;margin:7px auto 0!important;gap:3px!important}
.setup-footer .field{min-width:160px;max-width:220px;width:180px;gap:2px;text-align:center}
.setup-footer label{font-size:11px}.setup-footer input{background:#fff;color:#263140;border:1px solid #cbd3de;text-align:center;width:100%}
.start-game{font-size:21px!important;font-weight:900!important;padding:15px 46px!important;min-width:230px;border-radius:10px!important;background:#e9822b!important;border-color:#d66e19!important}
.player{background:#fff!important;border:1px solid #e1e5eb!important;border-left:5px solid var(--team)!important;padding:0 0 8px!important;overflow:hidden}
.player-teamhead{display:flex;align-items:center;gap:0;margin:0 0 5px!important}
.player-teamhead img{width:100%;height:42px;object-fit:cover;display:block}
.player .stats{color:#596575!important;padding:0 8px}
.execution-card-panel{padding:0!important;margin-left:-5px!important;min-width:0}
.execution-card-panel h2,#executioncardtitle{display:none!important}
.execution-card-stack{gap:5px!important}
.execution-card-stack img:first-child{width:66px!important;height:66px!important;object-fit:contain;margin-top:0!important}
.execution-card-stack img:last-child{width:112px!important;max-width:100%;height:auto;object-fit:contain;border-radius:4px;box-shadow:none}
.execution-dice{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px;width:100%;margin-top:6px;justify-items:center}
.execution-dice img{width:100%;max-width:52px;aspect-ratio:1;object-fit:contain;background:#fff;border:0;border-radius:8px;padding:1px}
.boardstage{grid-template-columns:minmax(0,1fr) 120px!important;gap:3px!important;align-items:start}.execution-card-panel{align-self:start!important;margin-top:0!important;padding-top:0!important}.boardpanel{padding:2px!important}.boardwrap{border-radius:3px!important}
#planboardpanel{margin-top:8px!important;padding:12px!important;overflow:visible}
#planboardview{width:100%!important;margin:125px auto 50px!important;overflow:visible}
.planboardview{width:100%;}
.plan-slot.inactive,.plan-slot:disabled{opacity:1!important;filter:none!important}
.prompt{background:#fff!important;border-color:#d8dce3!important}.prompt h2{color:#343e4c!important}
button{background:#f3f5f8;color:#263342;border-color:#ccd4df}button.primary{background:#e9822b!important;color:#fff!important;border-color:#d66e19!important}
select,input{background:#fff!important;color:#263342!important;border-color:#cbd3de!important}select option{background:#fff;color:#263342}
/* Bring all secondary pickers, dropdowns, and planning controls into the light theme. */
.plan-picker{background:#26334288!important}.plan-picker-dialog{background:#fff!important;color:#263342!important;border:1px solid #d6dce5!important;box-shadow:0 12px 40px #17233330!important}
.plan-picker-head h3{color:#263342!important}.plan-pick{background:#f7f9fb!important;color:#263342!important;border:1px solid #d6dce5!important}.plan-pick small{color:#596575!important}
.plan-card,.plan-action,.plan-unit{background:#f7f9fb!important;color:#263342!important;border-color:#d6dce5!important}.plan-card span,.plan-unit span,.plan-action-head span{color:#596575!important}
.plan-action.active{background:#e8f7f4!important;border-color:#159d9b!important}.choice{background:#f4f6f9!important;color:#263342!important}.plan-status{color:#596575!important}
.bidboardview,.bidboardview *{color:#263342}
.plan-lock-in{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);z-index:8;font-size:17px;font-weight:900;padding:12px 25px;box-shadow:0 3px 14px #1b263b22;white-space:nowrap}
.summary-team{border:1px solid #e1e5eb;border-radius:9px;padding:0;margin:7px 0;background:#fff;overflow:hidden}
.summary-team-head{display:flex;flex-direction:column;align-items:stretch;gap:3px}
.summary-team-head img{width:100%!important;height:26px!important;object-fit:cover!important;display:block;flex:none;margin:0}
.summary-team-head strong{flex:1}.summary-team-head span{font-weight:900;color:#273342;text-align:center;font-size:16px;padding:3px 6px}
.summary-detail{font-size:11px;color:#566272;margin:0!important;padding:0 8px 8px;line-height:1.45;text-align:center}
.wallline{stroke-width:24!important;filter:drop-shadow(0 0 2px #fff) drop-shadow(0 0 1px #fff)}.wallline.wall-outline{stroke-width:34!important;filter:none}
.current-turn-highlight{stroke-width:6!important;filter:drop-shadow(0 0 2px #fff)!important}
@media(max-width:950px){.setup-seat{width:23%!important}.setup-combination-controls{width:45%!important}.setup-arena{min-height:590px}.boardstage{grid-template-columns:minmax(0,1fr) 110px!important}.execution-card-stack img:last-child{width:100px!important}}
@media(max-width:650px){#planboardview{margin:42px auto 20px!important}.setup-seat{width:24%!important;padding:4px!important}.setup-seat .team-banner{height:30px!important;margin:-4px -4px 2px;width:calc(100% + 8px)}.switch-label small{display:none}.setup-arena{min-height:540px}.setup-combination-controls{width:50%!important}.setup-seat .profile-field select{font-size:9px;padding:3px}.boardstage{grid-template-columns:minmax(0,1fr) 92px!important}.execution-card-stack img:first-child{width:52px!important;height:52px!important}.execution-card-stack img:last-child{width:84px!important}}

/* v2.2.53 layout refinements */
.setup-arena{margin-top:4px!important;min-height:560px!important}
.setup-seat{width:24%!important}
.setup-seat:nth-child(1),.setup-seat:nth-child(2),.setup-seat:nth-child(3){left:14%!important}
.setup-seat:nth-child(4),.setup-seat:nth-child(5),.setup-seat:nth-child(6){left:86%!important}
.setup-board-nav{gap:4px!important}
.setup-board-nav button,.setup-stepper button{padding:1px 3px!important}
.setup-combination-controls{width:39%!important;bottom:5px!important;gap:0!important}
.setup-stepper{gap:3px!important}
.setup-footer{margin-top:4px!important;gap:2px!important}
#setup{padding:12px!important}
.boardpanel{width:min(100%,1050px)!important;max-width:1050px!important;padding:4px!important;align-self:center}
.boardwrap{width:100%;min-height:0!important;aspect-ratio:1/1}
.boardwrap svg{display:block;width:100%;height:100%;max-height:86vh}
.phaseboardpanel{width:min(100%,1050px)!important;max-width:1050px!important;padding:5px!important;align-self:center}
#bidboardpanel{margin-top:0!important}
#planboardpanel{margin-top:0!important;padding:5px 5px 8px!important}
#planboardview{width:100%!important;margin:135px auto 65px!important}
.players{display:flex!important;flex-direction:column!important;gap:9px!important}
.player{width:100%;margin:0!important}
.player-teamhead{position:relative!important;width:100%!important;margin:0!important;padding:0!important;min-height:0!important;overflow:hidden!important}
.player-teamhead img{width:100%!important;height:auto!important;aspect-ratio:2200/370!important;object-fit:fill!important;margin:0!important;padding:0!important}
.player.active-turn{outline:4px solid #159d9b!important;outline-offset:2px;background:#e4f7f4!important;box-shadow:0 0 0 3px #159d9b33!important}.player.active-turn .stats{font-weight:800!important;color:#263342!important}
.turn-arrow{display:none!important}
.bid-hint{display:none!important}
.player.active-turn{outline:4px solid #159d9b!important;outline-offset:2px;background:#e4f7f4!important;box-shadow:0 0 0 3px #159d9b33!important}.player.active-turn .stats{font-weight:800!important;color:#263342!important}
.instructions-footer{display:flex;justify-content:center;margin:8px auto 0}.instructions-footer button{font-weight:800;padding:9px 24px;border:1px solid #159d9b;color:#137f7d;background:#f0fbfa}.manual-viewer{position:fixed;inset:0;z-index:2000;background:#172333bb;display:flex;align-items:center;justify-content:center;padding:16px}.manual-viewer.hidden{display:none}.manual-dialog{width:min(1500px,98vw);height:min(97vh,1600px);background:#fff;border-radius:12px;box-shadow:0 12px 50px #0005;display:flex;flex-direction:column;overflow:hidden}.manual-head{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 12px;border-bottom:1px solid #d8dee8;color:#263342}.manual-dialog img{display:block;width:100%;height:100%;min-height:0;object-fit:contain;background:#f3f4f6}.manual-head .row{gap:4px}.manual-head button{padding:6px 10px}@media(max-width:650px){.manual-head{flex-wrap:wrap}.manual-head .row{width:100%;justify-content:space-between}}

/* v2.2.56 visual and layout corrections */
.setup-footer{display:grid!important;grid-template-columns:1fr auto 1fr;align-items:end!important;gap:10px!important;width:100%;margin:8px auto 0!important}
.setup-start-stack{grid-column:2;display:flex;flex-direction:column;align-items:center;gap:3px}
.setup-footer #setupmsg{grid-column:1;grid-row:1;align-self:center;justify-self:start}
.setup-footer .instructions-btn{grid-column:3;grid-row:1;justify-self:end;align-self:end;font-size:14px!important;font-weight:800!important;padding:10px 18px!important;border-radius:9px!important;background:#e9822b!important;border:1px solid #d66e19!important;color:#fff!important}
.setup-footer .seed-field{width:180px!important;min-width:150px!important;max-width:180px!important;margin:0!important}
.setup-footer .seed-field label{text-align:center}
.instructions-footer{display:none!important}
.boardpanel{width:min(100%,980px)!important;max-width:980px!important;padding:0!important}
.boardstage{grid-template-columns:minmax(0,1fr) 112px!important;gap:2px!important;align-items:start!important}
.boardwrap{min-height:0!important;aspect-ratio:1/1!important;padding:0!important;margin:0!important}
.boardwrap svg{display:block;width:100%!important;height:auto!important;max-height:none!important}
.execution-card-panel{align-self:start!important;margin:0!important;padding:0!important;transform:translateY(0)!important}
.execution-card-stack{align-items:flex-start!important;gap:5px!important}
.execution-card-stack img:first-child{margin:0!important}
.shot-particle{stroke:#fff;stroke-width:2.5;filter:drop-shadow(0 0 4px #111)}
.summary-team-head img{height:24px!important;object-fit:cover!important}
.setup-board-nav strong{font-size:22px!important}
.combo-stepper strong img{width:40px!important;height:40px!important}
@media(max-width:650px){.setup-footer{grid-template-columns:1fr 1fr!important}.setup-start-stack{grid-column:1!important}.setup-footer #setupmsg{display:none}.setup-footer .instructions-btn{grid-column:2!important;grid-row:1!important;align-self:end!important}.boardstage{grid-template-columns:minmax(0,1fr) 88px!important}.boardpanel{width:100%!important}}

/* v2.2.69: supplied app artwork, icon-based execution feedback, and card-safe phase boards */
body{background:#f4f6f8 url('/assets/ui/background.webp') center center/cover fixed no-repeat!important}
header{background:rgba(255,255,255,.92)!important;color:#263342!important;border-bottom:1px solid #d8dee6!important;min-height:78px}
header .app-logo{display:block;height:58px;width:auto;max-width:min(58vw,520px);object-fit:contain}
header #newgame{background:#e9822b!important;color:#fff!important;border-color:#d66e19!important;font-weight:850;padding:10px 18px}
.panel{background:rgba(255,255,255,.94)!important;backdrop-filter:blur(2px)}
.setup-arena{background:rgba(255,255,255,.84)!important}
.metric-row{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-top:5px}
.metric{display:inline-flex;align-items:center;gap:3px;white-space:nowrap;font-weight:750;color:#344052}
.metric img{width:18px;height:18px;object-fit:contain}
.summary-detail{display:flex;align-items:center;justify-content:center;gap:10px;flex-wrap:wrap}
.summary-metric{display:inline-flex;align-items:center;gap:3px;white-space:nowrap;font-weight:750}
.summary-metric img{width:22px;height:22px;object-fit:contain}
.action-symbol,.action-symbol-overlay,.result-symbol{filter:drop-shadow(0 2px 3px #1118)}
/* Phase panels size to their actual contents; no spacer padding or fixed-height tricks. */
#bidboardpanel{height:auto!important;min-height:0!important;padding:8px 12px!important;box-sizing:border-box!important}
#bidboardpanel.single-layout{padding-bottom:8px!important}
#bidboardpanel .bidboards-row{align-items:flex-start}
#planboardpanel{height:auto!important;min-height:0!important;padding:8px!important;display:block!important;box-sizing:border-box!important}
#planboardview{width:100%!important;margin:0 auto!important;overflow:visible}
@media(max-width:950px){
 header .app-logo{height:48px}
}
@media(max-width:650px){
 header{min-height:64px;padding:8px 10px!important}
 header .app-logo{height:40px;max-width:58vw}
 header #newgame{font-size:12px;padding:8px 10px}
 .summary-detail{gap:5px}
 .summary-metric img{width:18px;height:18px}
}


/* v2.2.70 requested setup, phase-board, and presentation refinements */
.diagnostics-head{display:flex;align-items:center;justify-content:space-between;gap:10px}.diagnostics-head h2{margin:0}.diagnostics-head button{font-size:11px;padding:5px 9px}.first-player-marker{flex:none}

.panel{background:rgba(27,27,41,.70)!important}
#setup{background:transparent!important;border:0!important;box-shadow:none!important}
.setup-seat{background:rgba(37,36,56,.70)!important}
.player{background:rgba(37,36,56,.70)!important}
.summary-team{background:rgba(255,255,255,.70)!important}
header{background:rgba(20,24,32,.86) url('/assets/ui/header_background.webp') center/cover no-repeat!important;color:#fff!important;border-bottom:1px solid #ffffff33!important}
header #newgame{background:#e9822b!important;color:#fff!important}
.setup-board-panel{padding:12px!important;margin-bottom:14px}
.setup-board-preview{display:block;width:min(100%,760px);max-height:520px;object-fit:contain;margin:8px auto 2px;border-radius:8px}
.team-selection-panel{padding:14px!important}
.setup-seats{position:relative!important;inset:auto!important;display:grid!important;grid-auto-flow:column;grid-template-rows:repeat(3,auto);grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;pointer-events:auto!important}
.setup-seat{position:relative!important;left:auto!important;top:auto!important;transform:none!important;width:100%!important;min-height:0!important;grid-template-columns:56px 1fr!important;box-shadow:0 3px 10px #0003}
.setup-seat .team-banner{width:100%;height:45px;object-fit:contain;grid-row:span 2}
.setup-seat .field{grid-column:1/-1!important}
.setup-seat input[type=text],.setup-seat select{width:100%;min-width:0}
.setup-combination-controls{position:relative!important;left:auto!important;bottom:auto!important;transform:none!important;width:100%!important;display:flex;justify-content:center;gap:18px;margin-top:14px}
.setup-arena{display:none!important}
#bidboardpanel{min-height:850px!important;padding:14px 18px 300px!important;overflow:visible!important}
#bidboardpanel.single-layout{min-height:880px!important;padding-bottom:320px!important}
.bidboardview{width:100%;overflow:visible}
.bid-order-wrap{width:100%;text-align:center;margin:2px auto 16px}
.bid-order-title{font-weight:900;font-size:18px;margin-bottom:8px}
.bid-order-line{display:flex;justify-content:center;align-items:center;gap:12px;flex-wrap:wrap}
.bid-order-team{display:flex;flex-direction:column;align-items:center;gap:3px;opacity:.58;min-width:70px;padding:4px 7px;border-radius:8px}
.bid-order-team img{width:68px;height:28px;object-fit:contain}
.bid-order-team span{font-size:11px;font-weight:800}
.bid-order-team.bidding-now{opacity:1;background:#f28c2833;outline:2px solid #f28c28;box-shadow:0 0 10px #f28c2866}
#planboardpanel{width:100%!important;min-height:820px!important;padding:185px 18px 185px!important;margin:0!important;overflow:visible!important}
#planboardview{width:100%!important;margin:0 auto!important;overflow:visible!important}
.boardstage{position:relative}
.execution-side-panel{display:none;flex-direction:column;align-items:center;justify-content:flex-start;gap:7px;min-width:0}
.execution-card-panel{align-self:center!important;margin:0!important;padding:0!important;transform:none!important;text-align:center!important}
.execution-card-stack{align-items:center!important;gap:5px!important}
.execution-card-stack img:first-child{width:66px!important;height:66px!important}
.execution-card-stack img:last-child{width:112px!important;max-width:100%!important}
.phase-info{font-weight:900;font-size:17px;line-height:1.25;text-align:center;margin:0 0 9px;color:var(--text)}
.phase-info div:first-child{font-size:19px}
.board-summary-overlay{position:absolute;z-index:20;left:50%;top:50%;transform:translate(-50%,-50%);width:min(86%,760px);max-height:88%;overflow:auto;background:rgba(250,251,253,.82);color:#273342;border:2px solid #59677a;border-radius:14px;padding:14px;box-shadow:0 12px 44px #0009}
.boardpanel{position:relative}
.summary-team-head img{height:20px!important}
.player-teamhead img{height:30px!important}
.player .stats b{display:flex;align-items:center;gap:5px}
.first-player-marker{width:18px;height:18px;object-fit:contain;vertical-align:middle}
.vp-score{display:inline-flex;align-items:center;gap:3px;color:#263342;font-weight:950}
.vp-score img{width:18px;height:18px;object-fit:contain}
.execution-card-stack{align-items:center!important}
@media(max-width:850px){.setup-seats{grid-auto-flow:column;grid-template-rows:repeat(3,auto);grid-template-columns:repeat(2,minmax(0,1fr))}.setup-seat{width:100%!important}#bidboardpanel{min-height:700px!important;padding-bottom:260px!important}#planboardpanel{min-height:640px!important;padding:110px 8px 110px!important}.execution-card-stack img:last-child{width:84px!important}.execution-card-stack img:first-child{width:52px!important;height:52px!important}}
@media(max-width:560px){.setup-seats{grid-auto-flow:row;grid-template-rows:none;grid-template-columns:1fr}.setup-combination-controls{flex-direction:column;align-items:center}.bid-order-line{gap:5px}.bid-order-team img{width:50px;height:22px}#planboardpanel{padding-top:80px!important;padding-bottom:80px!important}.board-summary-overlay{width:94%;padding:8px}}



/* v2.2.71 UI and animation refinements */
.panel{background:rgba(255,255,255,.70)!important}.player{background:rgba(255,255,255,.70)!important}.summary-team{background:rgba(255,255,255,.70)!important}
header .app-logo{height:88px!important;max-width:min(72vw,700px)!important}
.setup-top-row{display:grid;grid-template-columns:minmax(0,1fr) minmax(220px,290px);gap:10px;align-items:stretch}.setup-board-panel{margin:0!important;min-width:0}.setup-control-panel{display:flex;flex-direction:column;justify-content:center;min-width:0}.setup-control-panel h2{text-align:center;margin:0 0 14px}.setup-control-panel .setup-combination-controls{position:static!important;left:auto!important;bottom:auto!important;transform:none!important;width:100%!important;margin:0!important;gap:18px!important}.setup-control-panel .setup-stepper{width:100%!important;padding:7px 8px!important;background:rgba(255,255,255,.55)!important;border:1px solid #d9dee6!important;border-radius:9px!important}.setup-control-panel .setup-stepper strong{font-size:14px!important}.setup-board-preview{width:100%;max-height:480px;object-fit:contain}
.team-selection-panel{margin-top:10px!important}.setup-seats{grid-template-columns:repeat(3,minmax(0,1fr))!important;grid-template-rows:repeat(2,auto)!important;grid-auto-flow:row!important;gap:6px!important}.setup-seat{padding:5px!important;gap:3px!important;grid-template-columns:minmax(0,1fr)!important}.setup-seat .team-banner{height:30px!important;margin:0!important;width:100%!important;object-fit:contain!important}.setup-seat .seat-switches{display:flex;justify-content:space-between;gap:2px;flex-wrap:nowrap}.setup-seat .switch-label{gap:2px;font-size:9px!important}.setup-seat .switch-label small{font-size:9px!important;display:inline!important}.setup-seat .switch{width:22px;height:13px}.setup-seat .switch:after{width:9px;height:9px}.setup-seat .switch-label input:checked+.switch:after{transform:translateX(9px)}.setup-seat .profile-field input,.setup-seat .profile-field select{font-size:10px!important;padding:4px!important}
#bidboardpanel,#planboardpanel{min-height:0!important;height:auto!important;padding:10px!important;margin:0!important;overflow:visible!important}#bidboardpanel{padding-bottom:10px!important}#bidboardpanel.single-layout{min-height:0!important;padding-bottom:10px!important}.bidboardview,.bidboards-row{height:auto!important;min-height:0!important}.bidboards-row{align-items:flex-start!important}#planboardpanel{padding:8px!important}#planboardview{width:66.6667%!important;max-width:100%!important;margin:0 auto!important;padding:0!important;overflow:visible!important}.planboardview{position:relative;width:100%!important;aspect-ratio:2999/1199;min-height:0!important}.planboardview .plan-art{width:100%;height:100%;object-fit:fill}.plan-slot.card-slot{width:18.45%!important;height:72%!important}.plan-slot.card-slot img{width:100%;height:100%;object-fit:contain}.plan-slot.unit-slot{width:13.8%!important;height:31%!important}
.actionline{stroke-width:9!important}.move-action-line{stroke-width:11!important;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:none!important}.shot-action-line{stroke-width:6!important;stroke-dasharray:10 7!important}.grenade-ray{stroke:#14532d!important;stroke-width:11!important;stroke-dasharray:none!important}.grenade-particle{filter:drop-shadow(0 0 4px #fff)}#roundsummarypanel{background:rgba(255,255,255,.82)!important}#roundsummarypanel .summary-team-head img{height:18px!important}.board-summary-overlay{background:rgba(255,255,255,.92)!important}
@media(max-width:850px){.setup-top-row{grid-template-columns:minmax(0,1fr) 210px}.setup-seats{gap:5px!important}#planboardview{width:66.6667%!important}}
@media(max-width:620px){.setup-top-row{grid-template-columns:1fr}.setup-control-panel .setup-combination-controls{gap:7px!important}.setup-seats{grid-template-columns:repeat(2,minmax(0,1fr))!important;grid-template-rows:none!important}#planboardview{width:100%!important}.plan-slot.card-slot{width:12.3%!important;height:48%!important}header .app-logo{height:64px!important}}


/* v2.2.72 requested layout and animation corrections */
.setup-top-row{grid-template-columns:minmax(0,.78fr) minmax(330px,1.22fr)!important;gap:12px!important}
.setup-board-panel{display:flex;align-items:center;justify-content:center;min-height:300px!important}
.setup-board-preview{width:100%!important;max-height:430px!important;object-fit:contain!important}
.setup-control-panel{gap:10px!important}
.setup-control-panel .setup-board-nav{position:static!important;left:auto!important;top:auto!important;transform:none!important;margin:0 auto 8px!important;width:100%;}
.setup-control-panel .setup-board-nav button{background:transparent!important;border:0!important;box-shadow:none!important}
.setup-control-panel .setup-stepper{background:transparent!important;border:0!important;box-shadow:none!important;padding:4px 2px!important}
.setup-control-panel .setup-stepper button{background:transparent!important;border:0!important;box-shadow:none!important}
.setup-control-panel .setup-combination-controls{gap:8px!important}
.setup-seats{grid-template-columns:repeat(2,minmax(0,1fr))!important;grid-template-rows:repeat(3,auto)!important;grid-auto-flow:column!important;gap:8px!important}
.setup-seat{width:100%!important;padding:0 0 7px!important;overflow:hidden!important;gap:5px!important;}
.setup-seat .team-banner{width:100%!important;height:42px!important;object-fit:cover!important;margin:0!important;border-radius:7px 7px 0 0!important}
.setup-seat .seat-switches,.setup-seat .profile-field{margin-left:7px!important;margin-right:7px!important;width:calc(100% - 14px)!important}
/* Team order: left blue/red/white; right brown/tan/green. */
#seat-blue{grid-column:1!important;grid-row:1!important}#seat-red{grid-column:1!important;grid-row:2!important}#seat-white{grid-column:1!important;grid-row:3!important}
#seat-orange{grid-column:2!important;grid-row:1!important}#seat-yellow{grid-column:2!important;grid-row:2!important}#seat-green{grid-column:2!important;grid-row:3!important}
#bidboardpanel,#planboardpanel{width:100%!important;max-width:980px!important;margin:0 auto!important;box-sizing:border-box!important;}
#bidboardpanel{min-height:980px!important;height:980px!important;padding:18px!important;display:flex;align-items:center;justify-content:center;overflow:visible!important}
#bidboardview{width:100%!important;max-width:100%!important;}
.bid-order-wrap{display:none!important}.bid-banner-row{display:flex;justify-content:center;align-items:center;gap:10px;margin:0 auto 14px;flex-wrap:wrap}.bid-banner{width:min(18%,150px);height:62px;object-fit:contain;opacity:.65;padding:3px;border-radius:7px}.bid-banner.bidding-now{opacity:1;background:#e9822b22;outline:2px solid #e9822b;box-shadow:0 0 10px #e9822b55}
.bid-board{width:100%!important;flex:1 1 100%!important;}
.bid-board:not(.single){width:50%!important;flex:1 1 50%!important;}
.bid-board>img.board-art{object-fit:contain!important}
.bidboards-row{width:100%!important;align-items:center!important;justify-content:center!important}
.bid-card-stack{width:22%!important}
#planboardpanel{min-height:680px!important;height:680px!important;padding:16px!important;display:flex!important;align-items:center!important;justify-content:center!important;overflow:visible!important}
#planboardview{width:66.6667%!important;max-width:100%!important;margin:0 auto!important;padding:0!important;overflow:visible!important;}
.planboardview{flex:none!important;}
#roundsummarypanel{display:none!important}
.board-summary-overlay{z-index:30!important;width:min(88%,760px)!important;}
.actionline{pointer-events:none!important}
.move-action-line{stroke-width:11!important;stroke-dasharray:none!important;stroke-linecap:round!important;stroke-linejoin:round!important}
.shot-action-line,.grenade-ray{stroke-width:6!important;stroke-dasharray:10 7!important;stroke-linecap:round!important;}
.grenade-ray{stroke:#14532d!important;marker-end:url(#shotArrow)!important}
@media(max-width:850px){.setup-top-row{grid-template-columns:minmax(0,.8fr) minmax(250px,1.2fr)!important}#bidboardpanel{height:760px!important;min-height:760px!important}#planboardpanel{height:600px!important;min-height:600px!important}.setup-seat .team-banner{height:36px!important}}
@media(max-width:620px){.setup-top-row{grid-template-columns:1fr!important}.setup-board-panel{min-height:220px!important}.setup-control-panel .setup-combination-controls{gap:5px!important}.setup-seats{grid-template-columns:repeat(2,minmax(0,1fr))!important;grid-template-rows:repeat(3,auto)!important}#bidboardpanel{height:520px!important;min-height:520px!important;padding:8px!important}#planboardpanel{height:480px!important;min-height:480px!important;padding:8px!important}#planboardview{width:100%!important}}



/* v2.2.73: startup sizing, phase panel visibility, and bid-board alignment */
.setup-top-row{grid-template-columns:minmax(0,1fr) minmax(0,1fr)!important;gap:12px!important}
.setup-board-panel,.setup-control-panel{width:100%!important;min-width:0!important;box-sizing:border-box!important}
.setup-board-panel{display:flex!important;align-items:center!important;justify-content:center!important;padding:8px!important;min-height:0!important}
.setup-board-preview{width:100%!important;max-width:none!important;height:auto!important;max-height:unset!important;aspect-ratio:1/1;object-fit:contain!important;margin:0!important}
.setup-control-panel{padding:14px!important}
.setup-control-panel .setup-board-nav,.setup-control-panel .setup-stepper{width:100%!important;box-sizing:border-box!important;gap:5px!important}
.setup-control-panel .setup-board-nav button,.setup-control-panel .setup-stepper button{flex:0 0 auto!important;width:32px!important;min-width:32px!important;padding:5px 3px!important}
.setup-control-panel .setup-board-nav strong,.setup-control-panel .setup-stepper strong{flex:1 1 auto!important;text-align:center!important;white-space:nowrap!important;font-size:17px!important}
.setup-control-panel .setup-stepper{background:transparent!important;border:0!important;box-shadow:none!important;padding:5px 0!important}
.setup-control-panel .setup-board-nav{background:transparent!important}
.setup-seats{gap:6px!important;column-gap:8px!important}
.setup-seat{width:88%!important;min-height:0!important;padding:5px!important;grid-template-columns:30px minmax(0,1fr)!important;gap:3px 5px!important;justify-self:center!important}
#bidboardpanel{padding:8px 8px 12px!important;min-height:0!important;height:auto!important}
#bidboardpanel .bidboards-row{align-items:flex-start!important;margin-top:0!important;padding-top:0!important}
#bidboardpanel .bidboardview{margin-top:0!important;padding-top:0!important}
#planboardpanel{margin-top:0!important}
@media(max-width:700px){.setup-top-row{grid-template-columns:minmax(0,1fr)!important}.setup-board-preview{max-height:420px!important}.setup-seat{width:94%!important}}

/* v2.2.75: content-driven phase panel sizing */
.boardstage{grid-template-columns:minmax(0,1fr) 210px!important;align-items:stretch!important}
.boardpanel{position:relative!important}
.execution-side-panel{min-height:100%;align-items:center!important;justify-content:flex-start!important;padding-top:0!important}
.execution-card-panel{margin-top:82px!important;transform:none!important}
.board-summary-overlay.summary-side-content{position:static!important;display:block!important;transform:none!important;left:auto!important;top:auto!important;width:100%!important;max-width:none!important;max-height:none!important;overflow:visible!important;margin-top:10px!important;padding:10px!important;box-shadow:none!important;background:rgba(255,255,255,.82)!important;border:1px solid #d9dee6!important;border-radius:9px!important}
#bidboardpanel{height:auto!important;min-height:0!important;display:block!important;padding:8px 12px!important;overflow:visible!important;box-sizing:border-box!important}
#bidboardpanel .bidboards-row{align-items:flex-start!important;justify-content:flex-start!important;margin-top:0!important;padding-top:0!important}
#bidboardpanel .bidboardview{margin-top:0!important;padding-top:0!important}
#planboardpanel{height:auto!important;min-height:0!important;display:block!important;padding:8px!important;box-sizing:border-box!important}
#planboardview{margin:0 auto!important}
#bidboardpanel[style*="display: none"],#planboardpanel[style*="display: none"]{display:none!important}
@media(max-width:850px){.boardstage{grid-template-columns:minmax(0,1fr) 150px!important}}
@media(max-width:620px){.boardstage{grid-template-columns:minmax(0,1fr) 112px!important}.execution-card-panel{margin-top:58px!important}}
/* v2.2.89: movement starts from the published path origin regardless of engine position; v2.2.76: size phase panels to the complete visual bounds of their contents */
#bidboardpanel,#planboardpanel{height:auto!important;min-height:0!important;max-height:none!important;box-sizing:border-box!important;overflow:visible!important;padding:8px!important;display:block!important}
#bidboardview,.bidboardview,.bidboards-row{height:auto!important;min-height:0!important;overflow:visible!important}
.bidboards-row{align-items:flex-start!important}
.bid-board{position:relative!important;display:block!important;flex:1 1 50%!important;width:50%!important;aspect-ratio:2999 / 1978.35!important;overflow:visible!important}
.bid-board.single{width:100%!important;flex-basis:100%!important;aspect-ratio:2999 / 1978.35!important}
.bid-board-canvas{position:absolute!important;left:0!important;top:0!important;width:100%!important;height:auto!important;aspect-ratio:2999 / 1199!important;overflow:visible!important}
.bid-board-canvas>.board-art{position:absolute!important;inset:0!important;width:100%!important;height:100%!important;object-fit:fill!important}
.bid-board-canvas .bid-cell-hit,.bid-board-canvas .bid-card-stack{position:absolute!important}
#planboardpanel{display:block!important}
#planboardview.planboardview{position:relative!important;width:66.6667%!important;max-width:100%!important;height:auto!important;min-height:0!important;margin:0 auto!important;padding:0!important;aspect-ratio:2999 / 2901.58!important;overflow:visible!important;box-sizing:border-box!important}
.planboard-canvas{position:absolute!important;left:0!important;top:30%!important;width:100%!important;height:41.322314%!important;overflow:visible!important}
.planboard-canvas>.plan-art{position:absolute!important;inset:0!important;width:100%!important;height:100%!important;object-fit:fill!important}
.planboard-canvas>.plan-slot{position:absolute!important}
.planboard-canvas>.plan-lock-in{position:absolute!important;left:50%!important;bottom:-8%!important;right:auto!important;top:auto!important;transform:translateX(-50%)!important;z-index:10!important;width:max-content!important;min-width:0!important;max-width:calc(100% - 12px)!important;padding:6px 12px!important;font-size:13px!important;line-height:1.2!important;font-weight:800!important;white-space:nowrap!important;box-sizing:border-box!important}
@media(max-width:620px){#planboardview.planboardview{width:100%!important}#bidboardpanel,#planboardpanel{padding:6px!important}}

/* v2.2.77: transparent planning canvas and full bid-card containment */
#planboardview.planboardview,
#planboardview .planboard-canvas {
  background: transparent !important;
}
#planboardview.planboardview {
  overflow: visible !important;
}
#planboardview .planboard-canvas {
  overflow: visible !important;
}
/* The bid board artwork is only the upper portion. Reserve enough layout
   height for the complete three-card overlapping stack. The stack starts
   at 78% of the 1199-unit artwork; its cards are 22% of board width and
   overlap by 55% of each card width. */
#bidboardpanel .bid-board,
#bidboardpanel .bid-board.single {
  aspect-ratio: 2999 / 3360 !important;
  height: auto !important;
  min-height: 0 !important;
  overflow: visible !important;
  box-sizing: border-box !important;
}
#bidboardpanel .bid-board-canvas {
  position: absolute !important;
  left: 0 !important;
  top: 0 !important;
  width: 100% !important;
  height: auto !important;
  aspect-ratio: 2999 / 1199 !important;
  overflow: visible !important;
}
#bidboardpanel .bid-card-stack {
  overflow: visible !important;
  z-index: 5 !important;
}
#bidboardpanel .bidboards-row,
#bidboardpanel #bidboardview {
  overflow: visible !important;
}

/* v2.2.80: enlarge and center the startup board preview within its panel */
.setup-board-panel{
  display:flex!important;
  align-items:center!important;
  justify-content:center!important;
  padding:0!important;
  aspect-ratio:1 / 1!important;
  min-width:0!important;
  box-sizing:border-box!important;
  overflow:hidden!important;
}
#setupboardpreview.setup-board-preview{
  display:block!important;
  width:100%!important;
  height:100%!important;
  max-width:none!important;
  max-height:none!important;
  margin:0 auto!important;
  object-fit:contain!important;
  object-position:center center!important;
  flex:1 1 auto!important;
}

/* v2.2.81: final setup preview and planning lock-button alignment */
.setup-board-panel{
  display:flex!important;
  align-items:center!important;
  justify-content:center!important;
  overflow:hidden!important;
  position:relative!important;
}
#setupboardpreview.setup-board-preview{
  display:block!important;
  width:108%!important;
  height:108%!important;
  max-width:none!important;
  max-height:none!important;
  flex:0 0 108%!important;
  margin:0!important;
  object-fit:contain!important;
  object-position:center center!important;
  transform:none!important;
}
#planboardview.planboardview{
  margin-left:auto!important;
  margin-right:auto!important;
}
#planboardview .planboard-canvas>.plan-lock-in{
  left:50%!important;
  right:auto!important;
  margin-left:0!important;
  margin-right:0!important;
  transform:translateX(-50%)!important;
  width:max-content!important;
  min-width:0!important;
  max-width:calc(100% - 12px)!important;
  display:block!important;
  text-align:center!important;
}
/* v2.2.82: enlarge Game setup controls; keep board names regular weight */
.setup-control-panel{padding:20px!important}
.setup-control-panel>h2{font-size:30px!important;line-height:1.2!important;margin-bottom:15px!important}
.setup-control-panel .setup-board-nav{gap:18px!important;margin:12px 0 18px!important}
.setup-control-panel .setup-board-nav strong{font-size:30px!important;font-weight:400!important;min-width:165px!important;letter-spacing:.12em!important}
.setup-control-panel .setup-board-nav button,.setup-control-panel .setup-stepper button{font-size:40px!important;padding:3px 9px!important;line-height:1!important}
.setup-control-panel .setup-combination-controls{gap:15px!important;margin:22px auto 9px!important}
.setup-control-panel .setup-stepper{gap:18px!important}
.setup-control-panel .setup-stepper strong{font-size:19.5px!important;min-height:38px!important;font-weight:600!important}
.setup-control-panel .combo-stepper strong img{width:54px!important;height:54px!important}
/* v2.2.83: fit all team controls inside their panel and use white team cards */
.team-selection-panel{width:100%!important;min-width:0!important;box-sizing:border-box!important;padding:12px!important;overflow:visible!important}
.team-selection-panel>h2{display:none!important}
.team-selection-panel .setup-seats{position:relative!important;inset:auto!important;width:100%!important;max-width:100%!important;box-sizing:border-box!important;display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr))!important;grid-template-rows:repeat(3,auto)!important;grid-auto-flow:row!important;gap:8px!important;pointer-events:auto!important}
.team-selection-panel .setup-seat{position:relative!important;left:auto!important;top:auto!important;transform:none!important;width:100%!important;max-width:100%!important;min-width:0!important;min-height:0!important;height:auto!important;box-sizing:border-box!important;overflow:hidden!important;padding:0 0 7px!important;gap:5px!important;background:#fff!important;color:#273142!important;border:1px solid #d9dee6!important;border-top:4px solid var(--team)!important;border-radius:9px!important;box-shadow:0 2px 8px #25324718!important}
.team-selection-panel .setup-seat .team-banner{display:block!important;width:100%!important;max-width:100%!important;height:42px!important;object-fit:contain!important;margin:0!important;border-radius:6px 6px 0 0!important}
.team-selection-panel .setup-seat .seat-switches,.team-selection-panel .setup-seat .profile-field{width:calc(100% - 14px)!important;max-width:calc(100% - 14px)!important;min-width:0!important;margin-left:7px!important;margin-right:7px!important}
.team-selection-panel .setup-seat .seat-switches{display:flex!important;justify-content:space-between!important;gap:3px!important;flex-wrap:nowrap!important}
.team-selection-panel .setup-seat .switch-label{color:#4e5968!important;font-size:9px!important;gap:2px!important;white-space:nowrap!important}
.team-selection-panel .setup-seat .profile-field input,.team-selection-panel .setup-seat .profile-field select{width:100%!important;min-width:0!important;max-width:100%!important;box-sizing:border-box!important;background:#fff!important;color:#273142!important;font-size:10px!important;padding:4px!important}
@media(max-width:620px){.team-selection-panel .setup-seats{grid-template-columns:repeat(2,minmax(0,1fr))!important;grid-template-rows:repeat(3,auto)!important}.team-selection-panel .setup-seat .seat-switches{gap:1px!important}.team-selection-panel .setup-seat .switch-label{font-size:8px!important}}

/* v2.2.84: center planning lock-in; crop and align all board previews; enlarge setup labels */
#planboardview .planboard-canvas>.plan-lock-in{
  left:50%!important;
  top:50%!important;
  right:auto!important;
  bottom:auto!important;
  transform:translate(-50%,-50%)!important;
  margin:0!important;
}
.setup-board-panel{
  aspect-ratio:15.5 / 16!important;
  position:relative!important;
  overflow:hidden!important;
}
#setupboardpreview.setup-board-preview{
  position:absolute!important;
  left:0!important;
  top:-12.5%!important;
  width:116.129032%!important;
  height:112.5%!important;
  max-width:none!important;
  max-height:none!important;
  margin:0!important;
  flex:none!important;
  object-fit:fill!important;
  object-position:left top!important;
}
.setup-control-panel>h2{font-size:38px!important;line-height:1.15!important}
.setup-control-panel .setup-board-nav strong,
.setup-control-panel #selectedplayercount{
  font-size:36px!important;
  line-height:1.15!important;
  font-weight:400!important;
}

/* v2.2.85: segmented team controls and evenly distributed setup selectors */
.team-selection-panel .setup-seat{display:flex!important;flex-direction:column!important;align-items:stretch!important;gap:8px!important;padding:0 0 10px!important;background:#fff!important;color:#273142!important}
.team-selection-panel .setup-seat .team-banner{flex:0 0 auto!important;height:42px!important}
.team-selection-panel .setup-seat .seat-control-group,.team-selection-panel .setup-seat .profile-field{width:calc(100% - 16px)!important;max-width:calc(100% - 16px)!important;margin:0 8px!important;min-width:0!important}
.seat-control-group{display:flex;flex-direction:column;gap:3px;min-width:0}
.seat-control-label{font-size:9px;font-weight:750;letter-spacing:.07em;color:#667181;line-height:1.2}
.segmented-control{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:3px;padding:3px;background:#eef1f5;border:1px solid #d9dee6;border-radius:7px;min-width:0}
.segmented-control.three-way{grid-template-columns:repeat(3,minmax(0,1fr))}
.segment-option{min-width:0;padding:5px 3px!important;border:1px solid transparent!important;border-radius:5px!important;background:transparent!important;color:#536071!important;font-size:10px!important;font-weight:600!important;line-height:1.2!important;white-space:nowrap!important;box-shadow:none!important}
.segment-option.active{background:#159d9b!important;border-color:#159d9b!important;color:#fff!important;box-shadow:0 1px 3px #172b351c!important}
.segment-option:disabled,.segment-option.unavailable{background:#e3e6eb!important;border-color:#d8dce3!important;color:#a0a7b1!important;opacity:1!important;cursor:not-allowed!important}
.team-selection-panel .setup-seat .profile-field select,.team-selection-panel .setup-seat .profile-field input{font-size:10px!important;padding:5px 6px!important}
.setup-control-panel .setup-combination-controls{display:flex!important;flex-direction:column!important;justify-content:space-between!important;align-items:stretch!important;gap:22px!important;width:100%!important;margin:22px auto 9px!important}
.setup-control-panel .setup-board-nav{display:flex!important;justify-content:space-between!important;align-items:center!important;width:100%!important;gap:10px!important;margin:0!important}
.setup-control-panel .setup-stepper{display:flex!important;justify-content:space-between!important;align-items:center!important;width:100%!important;gap:10px!important;padding:0!important;margin:0!important}
.setup-control-panel .setup-board-nav strong,.setup-control-panel .setup-stepper strong{flex:1 1 auto!important;text-align:center!important}
@media(max-width:620px){.team-selection-panel .setup-seat .segment-option{font-size:9px!important;padding:5px 1px!important}.setup-control-panel .setup-combination-controls{gap:14px!important}}

.header-actions{display:flex;align-items:center;justify-content:flex-end;gap:10px;min-width:0;flex:1 1 480px;flex-wrap:wrap}.header-button,.room-code-badge{display:inline-flex;align-items:center;justify-content:center;background:#e9822b!important;border:1px solid #d66e19!important;color:#fff!important;border-radius:7px;padding:10px 18px!important;font-weight:850!important;white-space:nowrap;text-decoration:none}.header-button:hover{background:#d9731d!important}.room-code-badge{letter-spacing:1.5px;cursor:default}header{flex-wrap:wrap;row-gap:8px}header #newgame{background:#e9822b!important;color:#fff!important;border:1px solid #d66e19!important;border-radius:7px;font-weight:850;padding:10px 18px} @media(max-width:700px){header{padding:10px 12px;gap:8px}header .app-logo{max-width:100%;width:auto;height:48px;max-height:48px}header .header-actions{flex:1 1 100%;justify-content:flex-start;gap:7px}header .header-button,header #newgame,header .room-code-badge{font-size:12px!important;padding:8px 10px!important}}\n.history-heading{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}.history-heading h2{margin:0}.history-heading p{margin:4px 0 0}.history-overview{display:grid;gap:12px;margin:14px 0 18px}.history-overview-metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px}.history-overview-stat,.history-overview-card{background:rgba(255,255,255,.72);border:1px solid #d9dee6;border-radius:9px;padding:11px;color:#273342}.history-overview-stat small{display:block;color:#657184;font-size:11px}.history-overview-stat strong{display:block;font-size:20px;margin-top:3px}.history-overview-breakdowns{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px}.history-overview-card h3{font-size:13px;margin:0 0 8px}.history-overview-row{display:flex;justify-content:space-between;gap:8px;padding:4px 0;border-top:1px solid #e3e7ed;font-size:12px}.history-overview-row strong{font-variant-numeric:tabular-nums}@media(max-width:700px){.history-overview-metrics{grid-template-columns:1fr 1fr}.history-overview-breakdowns{grid-template-columns:1fr}}
.history-layout{display:grid;grid-template-columns:minmax(260px,.85fr) minmax(0,1.5fr);gap:14px;margin-top:14px}.history-row{display:block;width:100%;text-align:left;margin:0 0 8px;padding:12px;border:1px solid var(--line);border-radius:9px;background:var(--panel2);color:var(--text);cursor:pointer}.history-row.selected{border-color:var(--accent)}.history-row strong,.history-row small{display:block}.history-row small{margin-top:3px;color:var(--muted)}.history-detail{padding:14px;background:var(--panel2);border:1px solid var(--line);border-radius:9px;overflow-wrap:anywhere}.history-detail h3{margin:0 0 10px}.history-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin:10px 0}.history-stat{padding:9px;background:var(--panel);border-radius:7px}.history-stat strong{display:block;font-size:17px}.history-detail h4{margin:16px 0 6px}.history-detail pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:300px;overflow:auto;background:var(--panel);padding:10px;border-radius:7px;font-size:12px}.history-table{width:100%;border-collapse:collapse}.history-table th,.history-table td{text-align:left;padding:7px;border-bottom:1px solid var(--line);vertical-align:top}@media(max-width:760px){.history-layout{grid-template-columns:1fr}}
.batch-config{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:12px;margin:16px 0}.batch-config label{display:grid;gap:5px}.batch-config select[multiple]{min-height:116px}.batch-note{font-size:12px}.batch-profile-choices{display:grid;gap:5px;max-height:240px;overflow:auto;padding:7px;background:#f5f7fa;border:1px solid #d8dce3;border-radius:8px}.batch-profile-choice{display:flex!important;align-items:center;gap:8px;padding:7px 9px;border:1px solid #d8dce3;border-radius:6px;background:#fff;color:#222936!important;cursor:pointer}.batch-profile-choice:has(input:checked){background:#e5f5f1;border-color:#18a6a6;box-shadow:inset 0 0 0 1px #18a6a6}.batch-profile-choice:hover{border-color:#e9822b;background:#fff8f0}.batch-profile-choice input{width:17px;height:17px;accent-color:#18a6a6;margin:0}.batch-profile-choice span{font-size:12px;color:#222936!important;font-weight:600}.batch-progress{height:12px;border-radius:8px;background:var(--panel2);overflow:hidden;margin:12px 0}.batch-progress>div{height:100%;background:var(--accent);width:0;transition:width .2s}.batch-results-table{width:100%;border-collapse:collapse;margin-top:10px}.batch-results-table th,.batch-results-table td{text-align:left;padding:7px;border-bottom:1px solid var(--line)}
.setup-tools{margin-top:18px;border-top:1px solid var(--line);padding-top:12px}.setup-tools summary{cursor:pointer;color:var(--muted);font-weight:700;user-select:none}.setup-tools summary:hover{color:var(--text)}.setup-tools-actions{display:flex;gap:9px;flex-wrap:wrap;margin-top:12px}.setup-tools-actions button{min-width:145px}@media(max-width:600px){.setup-tools-actions{display:grid;grid-template-columns:1fr}.setup-tools-actions button{width:100%}}\n/* v2.2.90: mobile execution details below board; transparent board and round-summary surfaces */
.boardwrap{background:transparent!important}
#boardwrap{background:transparent!important}
#roundsummarypanel,.board-summary-overlay,.board-summary-overlay.summary-side-content{background:transparent!important}
@media(max-width:620px){
 .boardstage{display:flex!important;flex-direction:column!important;align-items:stretch!important;gap:10px!important}
 #boardwrap{width:100%!important;order:0!important}
 #executionsidepanel{display:flex!important;order:1!important;width:100%!important;min-height:0!important;flex-direction:row!important;flex-wrap:wrap!important;align-items:flex-start!important;justify-content:center!important;gap:10px!important;padding:8px 0!important}
 #phaseinfo{flex:1 0 100%!important;margin:0!important}
 #executioncardpanel{flex:1 1 100%!important;width:100%!important;margin:0!important;padding:0!important}
 #executioncardcontent{flex-direction:row!important;flex-wrap:wrap!important;align-items:center!important;justify-content:center!important;gap:10px!important}
 #executioncardcontent .execution-card-stack{flex-direction:row!important;flex-wrap:wrap!important;justify-content:center!important;gap:10px!important}
 #executioncardcontent .execution-card-stack img:first-child{width:66px!important;height:66px!important}
 #executioncardcontent .execution-card-stack img:last-child{width:min(34vw,150px)!important;max-width:100%!important}
 #executiondice{display:flex!important;flex-wrap:wrap!important;justify-content:center!important;align-items:center!important}
 #summarycontent.summary-side-content{position:static!important;order:3!important;flex:1 0 100%!important;width:100%!important;max-width:none!important;max-height:none!important;transform:none!important;margin:0!important;background:transparent!important;border:0!important;box-shadow:none!important;padding:8px 0!important}
}

/* v2.2.96: endgame summary sizing/transparency and larger planning-board art */
#summarycontent.board-summary-overlay:not(.summary-side-content){
  width:max-content!important;
  max-width:min(440px,calc(100% - 24px))!important;
  background:rgba(255,255,255,.78)!important;
  padding:12px!important;
}
#summarycontent .summary-team{
  background:rgba(255,255,255,.70)!important;
  border-color:rgba(150,160,174,.55)!important;
}
#summarycontent .summary-team-head,
#summarycontent .summary-detail{
  background:rgba(255,255,255,.42)!important;
}
#planboardview .plan-slot.unit-slot img{
  width:112%!important;height:112%!important;max-width:none!important;max-height:none!important;
  object-fit:contain!important;
}
#planboardview .plan-slot.card-slot img{
  width:108%!important;height:108%!important;max-width:none!important;max-height:none!important;
  object-fit:contain!important;
}
</style></head><body>
<header><img class="app-logo" src="/assets/ui/logo.webp" alt="Paint Arena"><div class="header-actions"><button class="header-button" type="button" onclick="openInstructions()">Instructions</button><button class="header-button" type="button" onclick="openContact()">Contact</button><button id="joingame" class="header-button" type="button" onclick="joinGame()">Join Game</button><span id="roomcodebadge" class="room-code-badge" style="display:none"></span><button id="newgame" class="header-button" onclick="newGame()" style="display:none">New Game</button></div></header><span id="phase" hidden></span><span id="gamesubtitle" hidden></span>
<section id="setup" class="panel" style="max-width:1100px;margin:18px auto;padding:20px">
<input id="boardsetup" type="hidden" value="bloom">
<div class="setup-top-row"><div class="panel setup-board-panel"><img id="setupboardpreview" class="setup-board-preview" src="/setup-boards/bloom.webp" alt="Bloom board preview"></div><div class="panel setup-control-panel"><h2>Game setup</h2><div class="setup-board-nav row"><button onclick="rotateBoard(-1)" aria-label="Previous board">◀</button><strong id="selectedboardname">BLOOM</strong><button onclick="rotateBoard(1)" aria-label="Next board">▶</button></div><div class="setup-combination-controls"><div class="setup-stepper"><button onclick="changePlayerCount(-1)" aria-label="Fewer players">◀</button><strong id="selectedplayercount">2 PLAYERS</strong><button onclick="changePlayerCount(1)" aria-label="More players">▶</button></div><div class="setup-stepper combo-stepper"><button onclick="changeCombination(-1)" aria-label="Previous team combination">◀</button><strong id="selectedcombination"></strong><button onclick="changeCombination(1)" aria-label="Next team combination">▶</button></div><div class="setup-control-mode"><span>PLAYER COMBINATIONS</span><div class="segmented-control" role="group" aria-label="Player combination mode"><button type="button" id="mode-human-ai" class="segment-option active" onclick="setPlayerMode('human-ai')">Human vs AI</button><button type="button" id="mode-human-only" class="segment-option" onclick="setPlayerMode('human-only')">Human only</button></div></div></div></div><div id="teamselectionpanel" class="panel team-selection-panel"><h2>Team selection</h2><div id="setuprows" class="setup-seats"></div></div>
<div class="setup-footer"><div class="setup-start-stack"><button class="primary start-game" onclick="startGame()">Start game</button><div class="field seed-field"><label for="seed">Random seed</label><input id="seed" type="number"></div></div><span id="setupmsg" class="muted"></span></div>
<details class="setup-tools"><summary>More tools — Game History, Statistics &amp; Batch Simulations</summary><div class="setup-tools-actions"><button class="header-button" type="button" onclick="openHistory()">Game History</button><button class="header-button" type="button" onclick="openStatistics()">Statistics</button><button class="header-button" type="button" onclick="openBatchSimulations()">Batch Simulations</button></div></details>
</section>
<section id="historypage" class="panel hidden" style="max-width:1250px;margin:18px auto;padding:20px"><div class="history-heading"><div><h2>Game History</h2><p class="muted">Completed Paint Arena games saved in Supabase.</p></div><div><button class="header-button" onclick="loadGameHistory()">Refresh</button> <button class="header-button" onclick="closeHistory()">Back</button></div></div><div id="historymessage" class="muted">Loading games…</div><div id="historyoverview" class="history-overview"></div><div class="history-layout"><div id="historylist" class="history-list"></div><div id="historydetail" class="history-detail"><p class="muted">Select a game to see its results and statistics.</p></div></div></section>
<section id="statisticspage" class="panel hidden" style="max-width:1500px;margin:18px auto;padding:20px"><div class="history-heading"><div><h2>Paint Arena Statistics</h2><p class="muted">Latest 250 completed games matching all selected filters.</p></div><div><button class="header-button" onclick="loadStatistics()">Refresh</button> <button class="header-button" onclick="closeStatistics()">Back</button></div></div><div id="statisticsmessage" class="muted">Loading statistics…</div><div class="stats-filters" style="display:flex;gap:10px;flex-wrap:wrap;align-items:end;margin:14px 0;padding:12px;background:var(--panel2);border:1px solid var(--line);border-radius:9px"><label>Human / AI / Mixed<br><select id="statsaitype" onchange="loadStatistics()"><option value="">All</option><option value="no_ai">Human only</option><option value="ai_only">AI only</option><option value="some_ai">Mixed</option></select></label><label>Difficulty<br><select id="statsdifficulty" onchange="loadStatistics()"><option value="">All</option><option value="hard">Hard AI</option><option value="medium">Medium AI</option><option value="easy">Easy AI</option></select></label><label>Board<br><select id="statsboard" onchange="loadStatistics()"><option value="">All boards</option></select></label><label># Players<br><select id="statsplayers" onchange="onStatisticsPlayerCountChanged()"><option value="">All</option></select></label><label>Team configuration<br><select id="statsteams" onchange="loadStatistics()"><option value="">All configurations</option></select></label><label>From date<br><input id="statsfrom" type="date" onchange="loadStatistics()"></label><label>To date<br><input id="statsto" type="date" onchange="loadStatistics()"></label><button class="header-button" type="button" onclick="clearStatisticsFilters()">Clear filters</button></div><div id="statisticscontent"></div></section>
<section id="batchpage" class="panel hidden" style="max-width:1250px;margin:18px auto;padding:20px">
 <div class="history-heading"><div><h2>Batch AI Simulations</h2><p class="muted">Run AI-only games in the background using the standard Paint Arena game engine. Completed games are also saved to your existing Game History.</p></div><button class="header-button" onclick="closeBatchSimulations()">Back</button></div>
 <div class="batch-config">
  <label>Number of games<br><input id="batchgames" type="number" min="1" max="500" value="20"></label>
  <label>Boards<div id="batchboardschoices" class="batch-profile-choices"></div><select id="batchboards" multiple size="6" hidden><option value="keep" selected>Keep</option><option value="bloom" selected>Bloom</option><option value="whirl" selected>Whirl</option><option value="tree" selected>Tree</option><option value="funnel" selected>Funnel</option><option value="spark" selected>Spark</option></select></label>
  <label>Player counts<div id="batchcountschoices" class="batch-profile-choices"></div><select id="batchcounts" multiple size="5" hidden><option value="2" selected>2 players</option><option value="3" selected>3 players</option><option value="4">4 players</option><option value="5">5 players</option><option value="6">6 players</option></select></label>
  <label>Team colors<div id="batchcolorschoices" class="batch-profile-choices"></div><select id="batchcolors" multiple size="6" hidden><option value="blue" selected>Blue</option><option value="red" selected>Red</option><option value="orange" selected>Brown</option><option value="yellow" selected>Tan</option><option value="green" selected>Green</option><option value="white" selected>White</option></select></label>
  <label>AI difficulty<br><select id="batchdifficulty" onchange="updateBatchProfiles()"><option value="medium" selected>Medium</option><option value="easy">Easy</option><option value="hard">Hard</option><option value="mixed">Any difficulty mix</option></select></label>
  <label class="batch-personality-field">AI personalities (select at least 2)<div id="batchprofilechoices" class="batch-profile-choices" aria-label="AI personalities"></div><select id="batchprofile" multiple size="7" hidden></select></label>
 </div>
 <p class="muted batch-note">Tournament mode: choose any combination of Easy, Medium, and Hard personalities. The runner cycles through board and team combinations, rotates seating, and balances personality combinations. Select at least as many personalities as the largest player count.</p>
 <div class="row" style="margin:12px 0"><button id="batchstart" class="primary" onclick="startBatchSimulations()">Start batch</button><button id="batchstop" onclick="stopBatchSimulations()" disabled>Stop batch</button><span id="batchmessage" class="muted"></span><span id="batchliveprogress" class="muted" aria-live="polite"></span></div>
 <div id="batchresults" class="history-overview"><p class="muted">No batch has been run in this session.</p></div>
</section>
<main id="gameui" class="hidden"><div class="maincolumn"><section class="panel boardpanel"><div class="boardstage"><div id="boardwrap" class="boardwrap"><svg id="board" class="artwork-board" viewBox="0 0 2048 2048" role="img" aria-label="Paint Arena board artwork with live game overlay" preserveAspectRatio="xMidYMid meet"></svg></div><div id="executionsidepanel" class="execution-side-panel"><div id="phaseinfo" class="phase-info"></div><section class="execution-card-panel" id="executioncardpanel" style="display:none"><div id="executioncardcontent"><div class="execution-card-stack"><img id="executionunittile" alt="Acting unit tile"><img id="executioncardimage" alt="Action card"></div><div id="executiondice" class="execution-dice" aria-label="Shot dice"></div></div></section><div id="summarycontent" class="board-summary-overlay" style="display:none"></div></div></div></section><section class="panel phaseboardpanel bidboard-panel" id="bidboardpanel"><div class="bidboard-panel-head"><h2>Bid board</h2><button id="bidboardtoggle" type="button" onclick="toggleBidBoard()" aria-expanded="false">Show</button></div><div id="bidboardcontent" class="bidboard-content hidden"><div id="bidboardview" class="bidboardview"></div></div></section><section class="panel phaseboardpanel planboard-panel" id="planboardpanel"><div class="planboard-panel-head"><h2>Planning board</h2><button id="planboardtoggle" type="button" onclick="togglePlanBoard()" aria-expanded="true">Hide</button></div><div id="planboardcontent" class="planboard-content"><div id="planboardview" class="planboardview"></div></div></section></div>
<aside class="side"><section class="panel wide"><h2>Execution order</h2><div id="players" class="players"></div></section><section class="panel prompt wide" id="promptpanel"><h2 id="prompttitle">Waiting for game</h2><div id="promptbody" class="promptbody"><span class="muted">The game is starting…</span></div></section>
<section class="panel wide"><h2>Recent game events</h2><div id="events" class="log"></div></section><section class="panel wide"><div class="diagnostics-head"><h2>AI planning diagnostics</h2><button id="diagnosticstoggle" type="button" onclick="toggleDiagnostics()">Show more</button></div><div id="planningperf" class="log hidden"></div></section></aside></main><div id="planpicker" class="plan-picker hidden" onclick="if(event.target===this)closePlanPicker()"><div class="plan-picker-dialog"><div class="plan-picker-head"><h3 id="planpicker-title">Choose</h3><button onclick="closePlanPicker()">Cancel</button></div><div id="planpicker-grid" class="plan-picker-grid"></div></div></div><div id="jointeammodal" class="plan-picker hidden" onclick="if(event.target===this)closeJoinTeamModal()"><div class="plan-picker-dialog" style="max-width:520px"><div class="plan-picker-head"><h3>Join the game</h3><button class="header-button" onclick="closeJoinTeamModal()">Cancel</button></div><label for="joinplayername">Your name</label><input id="joinplayername" type="text" maxlength="24" placeholder="Enter your name" style="width:100%;margin:8px 0 14px"><p class="muted">Select the team you want to play.</p><div id="jointeamchoices" class="plan-picker-grid"></div></div></div><div id="hostroommodal" class="plan-picker hidden"><div class="plan-picker-dialog" style="max-width:520px"><div class="plan-picker-head"><h3>Game room created</h3></div><p class="muted">Share this room code with the other human players:</p><div id="hostroomcode" style="font-size:28px;font-weight:900;letter-spacing:4px;text-align:center;padding:10px"></div><label for="hostplayername">Your name</label><input id="hostplayername" type="text" maxlength="24" placeholder="Enter your name" style="width:100%;margin:8px 0 14px"><button class="header-button" style="width:100%" onclick="confirmHostName()">Continue</button></div></div><div id="contactmodal" class="plan-picker hidden" onclick="if(event.target===this)closeContact()"><div class="plan-picker-dialog" style="max-width:560px"><div class="plan-picker-head"><h3>Contact Paint Arena</h3><button class="header-button" type="button" onclick="closeContact()">Close</button></div><p class="muted">Send a message directly to the Paint Arena developer.</p><form id="contactform" onsubmit="sendContact(event)"><label for="contactname">Your name</label><input id="contactname" type="text" maxlength="80" required autocomplete="name" style="width:100%;margin:6px 0 12px;padding:10px"><label for="contactemail">Your email</label><input id="contactemail" type="email" maxlength="254" autocomplete="email" style="width:100%;margin:6px 0 12px;padding:10px"><label for="contactmessage">Message</label><textarea id="contactmessage" maxlength="5000" required rows="6" style="width:100%;margin:6px 0 12px;padding:10px;resize:vertical"></textarea><div aria-hidden="true" style="position:absolute;left:-10000px"><label for="contactwebsite">Leave this field empty</label><input id="contactwebsite" type="text" tabindex="-1" autocomplete="off"></div><p id="contactstatus" class="plan-status" role="status"></p><button id="contactsubmit" class="header-button" type="submit" style="width:100%">Send message</button></form></div></div><div id="manualviewer" class="manual-viewer hidden" onclick="if(event.target===this)closeInstructions()"><div class="manual-dialog"><div class="manual-head"><strong>Paint Arena Instructions</strong><div class="row"><button onclick="manualMove(-1)">◀</button><span id="manualpagecount">Cover</span><button onclick="manualMove(1)">▶</button><button onclick="closeInstructions()">Close</button></div></div><img id="manualpage" src="/manual/BookPage1.webp" alt="Paint Arena instruction page"></div></div>
<script>
let state=null, renderedPromptSignature=null, pollInFlight=false, lastBoardRenderSignature=null;
let activeGameId='',activeSeatToken='',activeSeatColor='',activeRoomCode='';
const GAME_SESSION_KEY='paintArenaActiveSessionV1';
function saveGameSession(){try{if(activeGameId)localStorage.setItem(GAME_SESSION_KEY,JSON.stringify({game_id:activeGameId,seat_token:activeSeatToken,seat_color:activeSeatColor,room_code:activeRoomCode}));}catch(e){console.warn('Could not save Paint Arena reconnect information:',e);}}
function restoreGameSession(){try{const saved=JSON.parse(localStorage.getItem(GAME_SESSION_KEY)||'null');if(saved&&typeof saved.game_id==='string'&&saved.game_id){activeGameId=saved.game_id;activeSeatToken=typeof saved.seat_token==='string'?saved.seat_token:'';activeSeatColor=typeof saved.seat_color==='string'?saved.seat_color:'';activeRoomCode=typeof saved.room_code==='string'?saved.room_code:'';return true;}}catch(e){console.warn('Could not restore Paint Arena reconnect information:',e);}return false;}
function clearGameSession(){try{localStorage.removeItem(GAME_SESSION_KEY);}catch(e){}activeGameId='';activeSeatToken='';activeSeatColor='';activeRoomCode='';}
let lastActivitySent=0;
function noteGameActivity(){if(!activeGameId)return;const now=Date.now();if(now-lastActivitySent<30000)return;lastActivitySent=now;fetch(apiPath('/api/activity'),{method:'POST',headers:{'Content-Type':'application/json'},body:'{}',keepalive:true}).catch(()=>{});}
['pointerdown','keydown','input','change','touchstart'].forEach(type=>document.addEventListener(type,noteGameActivity,{passive:true}));
function apiPath(path){if(!activeGameId)return path;return path+(path.includes('?')?'&':'?')+'game_id='+encodeURIComponent(activeGameId)+(activeSeatToken?'&seat_token='+encodeURIComponent(activeSeatToken):'');}
let pendingJoinRoomCode='';let pendingJoinTeams=[];
function closeJoinTeamModal(){$('jointeammodal').classList.add('hidden');pendingJoinRoomCode='';pendingJoinTeams=[];}
async function selectJoinTeam(index){const team=pendingJoinTeams[index];if(!team)return;const playerName=$('joinplayername').value.trim();if(!playerName){$('joinplayername').focus();alert('Enter your name first.');return;}const r=await fetch('/api/join',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({room_code:pendingJoinRoomCode,color:team.color,player_name:playerName})});const j=await r.json();if(!r.ok){alert(j.error||'Could not join room.');return;}activeGameId=j.game_id;activeSeatToken=j.seat_token;activeSeatColor=j.seat_color;activeRoomCode=pendingJoinRoomCode;saveGameSession();closeJoinTeamModal();$('setup').classList.add('hidden');$('gameui').classList.remove('hidden');$('newgame').style.display='none';poll();}
async function confirmHostName(){const playerName=$('hostplayername').value.trim();if(!playerName){$('hostplayername').focus();alert('Enter your name first.');return;}const r=await fetch(apiPath('/api/name'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({player_name:playerName})});const j=await r.json();if(!r.ok){alert(j.error||'Could not save your name.');return;}saveGameSession();$('hostroommodal').classList.add('hidden');poll();}
async function joinGame(){const code=(prompt('Enter the six-character room code:')||'').trim().toUpperCase();if(!code)return;let rr=await fetch('/api/room?code='+encodeURIComponent(code),{cache:'no-store'});let room=await rr.json();if(!rr.ok){alert(room.error||'Room not found.');return;}pendingJoinTeams=room.available_teams||[];if(!pendingJoinTeams.length){alert('There are no unclaimed human teams in this room.');return;}pendingJoinRoomCode=code;$('joinplayername').value='';$('jointeamchoices').innerHTML=pendingJoinTeams.map((t,i)=>`<button class=\"header-button\" style=\"min-height:54px\" onclick=\"selectJoinTeam(${i})\">${esc(t.label)}</button>`).join('');$('jointeammodal').classList.remove('hidden');}
let historyGames=[];let selectedHistoryGame='';
function renderBatchChoices(id){const p=$(id),root=$(id+'choices');if(!p||!root)return;root.innerHTML=[...p.options].map(o=>'<label class="batch-profile-choice"><input type="checkbox" value="'+esc(o.value)+'" '+(o.selected?'checked':'')+' onchange="syncBatchChoices(this)"><span>'+esc(o.textContent)+'</span></label>').join('');}
function syncBatchChoices(box){const root=box.closest('.batch-profile-choices'),id=root.id.replace(/choices$/,'');const p=$(id);if(!p)return;const selected=new Set([...root.querySelectorAll('input:checked')].map(x=>x.value));[...p.options].forEach(o=>{o.selected=selected.has(o.value);});}
function updateBatchProfiles(){const d=$('batchdifficulty').value,p=$('batchprofile');if(!p)return;const previous=batchSelected('batchprofile');p.innerHTML=profileChoices('',d);if(p.options.length&&p.options[0].value==='random')p.options[0].remove();const retained=[...p.options].filter(o=>previous.includes(o.value));if(retained.length)retained.forEach(o=>o.selected=true);else [...p.options].forEach(o=>o.selected=true);renderBatchChoices('batchprofile');}
function initBatchChoices(){['batchboards','batchcounts','batchcolors'].forEach(renderBatchChoices);}
function batchSelected(id){return [...$(id+'choices').querySelectorAll('input:checked')].map(x=>x.value);}
function openBatchSimulations(){if(activeGameId){alert('Finish or leave the current game before opening batch simulations.');return;}$('setup').classList.add('hidden');$('batchpage').classList.remove('hidden');initBatchChoices();updateBatchProfiles();refreshBatchStatus();}
function closeBatchSimulations(){$('batchpage').classList.add('hidden');$('setup').classList.remove('hidden');}
async function startBatchSimulations(){
 const payload={games:Number($('batchgames').value)||20,boards:batchSelected('batchboards'),player_counts:batchSelected('batchcounts'),colors:batchSelected('batchcolors'),difficulty:$('batchdifficulty').value,profiles:batchSelected('batchprofile')};
 const r=await fetch('/api/batch/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const j=await r.json();$('batchmessage').textContent=j.message||'Unable to start batch.';if(r.ok){$('batchstart').disabled=true;$('batchstop').disabled=false;refreshBatchStatus();}
}
async function stopBatchSimulations(){await fetch('/api/batch/stop',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});$('batchmessage').textContent='Stopping after the current game step…';}
async function refreshBatchStatus(){
 try{const r=await fetch('/api/batch/status',{cache:'no-store'});const d=await r.json();renderBatchStatus(d);if(d.running){window.setTimeout(refreshBatchStatus,1200);}else{$('batchstart').disabled=false;$('batchstop').disabled=true;}}
 catch(e){$('batchmessage').textContent='Could not retrieve batch status.';}
}
function renderBatchStatus(d){
 const done=Number(d.completed||0),failed=Number(d.failed||0),total=Number(d.total||0),pct=total?Math.round((done+failed)/total*100):0;
 $('batchstart').disabled=!!d.running;$('batchstop').disabled=!d.running;
 $('batchmessage').textContent=d.running?(d.status||'Running'):(d.status==='complete'?'Batch complete':d.status==='stopped'?'Batch stopped':d.status==='error'?'Batch error: '+(d.error||'See Render logs for details.'):d.status==='idle'?'Ready':d.status||'Ready');
 const liveRound=Number(d.current_round||0),livePhase=String(d.current_phase||'').toLowerCase();$('batchliveprogress').textContent=d.running?(liveRound?'Current game: Round '+liveRound+' · '+(livePhase?livePhase[0].toUpperCase()+livePhase.slice(1):'Starting'):'Current game: starting…'):'';
 const wins=Object.entries(d.wins||{}).map(([c,n])=>teamDisplayName(c)+': '+n).join(' · ')||'No wins recorded';
 const averages=Object.entries(d.average_scores||{}).map(([c,n])=>teamDisplayName(c)+': '+n).join(' · ')||'No scores yet';
 const personalityRows=Object.entries(d.personality_stats||{}).map(([key,v])=>'<tr><td>'+esc(profileDisplayName(key))+'</td><td>'+v.played+'</td><td>'+v.wins+'</td><td>'+v.win_rate+'%</td><td>'+v.average_score+'</td><td>'+v.ties+'</td></tr>').join('');
 const matchupRows=Object.entries(d.head_to_head||{}).map(([key,v])=>{const pair=key.split('|');return '<tr><td>'+esc(profileDisplayName(pair[0]))+'</td><td>'+esc(profileDisplayName(pair[1]))+'</td><td>'+v.played+'</td><td>'+v.wins+'</td><td>'+(v.played?(100*v.wins/v.played).toFixed(1):'0.0')+'%</td></tr>';}).join('');
 const contextRows=Object.values(d.context_stats||{}).map(v=>'<tr><td>'+esc(v.board.toUpperCase())+'</td><td>'+esc(v.matchup.split(',').map(profileDisplayName).join(', '))+'</td><td>'+esc(profileDisplayName(v.personality))+'</td><td>'+v.played+'</td><td>'+v.wins+'</td><td>'+(v.played?(100*v.wins/v.played).toFixed(1):'0.0')+'%</td><td>'+(v.played?(v.points/v.played).toFixed(2):'0.00')+'</td></tr>').join('');
 const rows=(d.games||[]).slice().reverse().map(g=>'<tr><td>'+g.number+'</td><td>'+esc(g.board||'')+'</td><td>'+esc((g.players||[]).map(c=>teamDisplayName(c)+' ('+profileDisplayName((g.profiles||{})[c]||'')+')').join(', '))+'</td><td>'+esc(g.status||'')+'</td><td>'+esc(g.winner&&g.winner!=='TIE'?teamDisplayName(g.winner):(g.winner||g.error||''))+'</td><td>'+((g.standings||[]).map(p=>esc(teamDisplayName(p.color)+': '+p.points)).join('<br>'))+'</td></tr>').join('');
 $('batchresults').innerHTML='<div class="history-stats"><div class="history-stat"><strong>'+done+' / '+total+'</strong><span>Completed</span></div><div class="history-stat"><strong>'+failed+'</strong><span>Failed</span></div><div class="history-stat"><strong>'+Number(d.ties||0)+'</strong><span>Ties</span></div><div class="history-stat"><strong>'+pct+'%</strong><span>Progress</span></div></div><div class="batch-progress"><div style="width:'+pct+'%"></div></div><p class="muted">Wins by team: '+esc(wins)+'</p><p class="muted">Average final score by team: '+esc(averages)+'</p><h3>Personality tournament standings</h3><table class="batch-results-table"><thead><tr><th>Personality</th><th>Games</th><th>Wins</th><th>Win rate</th><th>Avg. score</th><th>Ties</th></tr></thead><tbody>'+personalityRows+'</tbody></table><h3>Head-to-head results</h3><table class="batch-results-table"><thead><tr><th>Personality</th><th>Opponent</th><th>Meetings</th><th>Wins</th><th>Win rate</th></tr></thead><tbody>'+matchupRows+'</tbody></table><h3>By board and personality matchup</h3><table class="batch-results-table"><thead><tr><th>Board</th><th>Matchup</th><th>Personality</th><th>Games</th><th>Wins</th><th>Win rate</th><th>Avg. score</th></tr></thead><tbody>'+contextRows+'</tbody></table><h3>Individual games</h3><table class="batch-results-table"><thead><tr><th>#</th><th>Board</th><th>Teams (personality)</th><th>Status</th><th>Winner / Error</th><th>Final scores</th></tr></thead><tbody>'+rows+'</tbody></table>';
}
function openHistory(){if(activeGameId){alert('Finish or leave the current game before opening history.');return;}$('setup').classList.add('hidden');$('historypage').classList.remove('hidden');loadGameHistory();}
function closeHistory(){$('historypage').classList.add('hidden');$('setup').classList.remove('hidden');}
function openStatistics(){if(activeGameId){alert('Finish or leave the current game before opening statistics.');return;}$('setup').classList.add('hidden');$('statisticspage').classList.remove('hidden');loadStatistics();}
function closeStatistics(){$('statisticspage').classList.add('hidden');$('setup').classList.remove('hidden');}
let statisticsGames=[];function updateStatisticsTeamOptions(){
 const players=$("statsplayers"),teams=$("statsteams");if(!players||!teams)return;
 const oldTeams=teams.value,selectedCount=Number(players.value||0),colors=["blue","red","orange","yellow","green","white"],configs=[];
 const choose=(start,left,picked)=>{if(left===0){configs.push(picked.join(","));return;}for(let i=start;i<=colors.length-left;i++)choose(i+1,left-1,picked.concat(colors[i]));};
 (selectedCount>=2&&selectedCount<=6?[selectedCount]:[2,3,4,5,6]).forEach(n=>choose(0,n,[]));
 teams.innerHTML='<option value="">All configurations</option>'+configs.map(v=>'<option value="'+esc(v)+'">'+v.split(",").length+' players · '+esc(v.split(",").map(x=>teamDisplayName(x)).join(" + "))+'</option>').join("");
 if(oldTeams&&configs.includes(oldTeams))teams.value=oldTeams;
 else if(oldTeams)teams.value="";
}
function onStatisticsPlayerCountChanged(){updateStatisticsTeamOptions();loadStatistics();}
function populateStatisticsFilters(games){
 const board=$("statsboard"),players=$("statsplayers");if(!board||!players)return;
 const oldBoard=board.value,oldPlayers=players.value,boards=["keep","bloom","whirl","tree","funnel","spark"],counts=["2","3","4","5","6"];
 board.innerHTML='<option value="">All boards</option>'+boards.map(v=>'<option value="'+esc(v)+'">'+esc(v.toUpperCase())+'</option>').join("");
 players.innerHTML='<option value="">All</option>'+counts.map(v=>'<option value="'+esc(v)+'">'+esc(v)+'</option>').join("");
 if(oldBoard)board.value=oldBoard;if(oldPlayers)players.value=oldPlayers;
 updateStatisticsTeamOptions();
}
function clearStatisticsFilters(){["statsboard","statsplayers","statsaitype","statsdifficulty","statsteams","statsfrom","statsto"].forEach(id=>{const el=$(id);if(el)el.value="";});loadStatistics();}
function renderStatistics(games){
 const completed=games||[],winnerFor=g=>String(g.winner||"").trim(),winnerPlayer=g=>(g.players||[]).find(p=>p.name===winnerFor(g)||p.display_name===winnerFor(g));
 const rowsTable=(headers,rows)=>'<div style="overflow-x:auto"><table class="history-table"><thead><tr>'+headers.map(h=>'<th>'+h+'</th>').join("")+'</tr></thead><tbody>'+rows+'</tbody></table></div>';
 const section=(title,html)=>'<div class="history-overview-card" style="margin:14px 0"><h3>'+title+'</h3>'+html+'</div>';
 const avg=(sum,n)=>n?(sum/n).toFixed(1):"—";
 const metric=(label,value)=>'<div class="history-overview-stat"><small>'+label+'</small><strong>'+value+'</strong></div>';
 const totalPlayers=completed.reduce((n,g)=>n+(g.players||[]).length,0);
 let html=section("Completed games",'<div class="history-overview-metrics">'+metric("Total number",completed.length)+metric("Players recorded",totalPlayers)+'</div>');
 const team={},position={},difficulty={},personality={},phase={},cards={};
 completed.forEach(g=>{
  const ps=g.players||[],standings=g.standings||[],win=winnerPlayer(g),winnerName=winnerFor(g);
  const byPlayer=p=>standings.find(x=>x.player===p.name||x.name===p.name||String(x.color||"").toLowerCase()===String(p.color||"").toLowerCase())||{};
  const startOrder=Array.isArray(g.game_data?.player_order)?g.game_data.player_order:(Array.isArray(g.player_order)?g.player_order:ps.map(p=>p.name));
  ps.forEach(p=>{
   const st=byPlayer(p),color=String(p.color||"Unknown"),won=!!(win&&(win.name===p.name||win.display_name===p.name||win.name===p.display_name));
   const src=st.breakdown||st.score_breakdown||{};
   const breakdown=st.breakdown||{};
   const row=team[color]||(team[color]={games:0,wins:0,points:0,red:0,green:0,blue:0,energy:0,kills:0,respawn:0,ability:0});
   row.games++;if(won)row.wins++;row.points+=Number(st.points)||0;if(Object.keys(breakdown).length)row.sourceSamples=(row.sourceSamples||0)+1;
   row.red+=Number(breakdown.red??st.red_points)||0;row.green+=Number(breakdown.green??st.green_points)||0;row.blue+=Number(breakdown.blue??st.blue_points)||0;
   row.energy+=Number(breakdown.energy??st.energy_points)||0;row.kills+=Number(breakdown.kill??st.kill_points)||0;row.respawn+=Number(breakdown.respawn??st.respawn_points??st.respawn_track_points)||0;row.ability+=Number(breakdown.ability??breakdown.abilities??st.ability_points??st.abilities_points??st.ability_track_points)||0;
   const index=startOrder.indexOf(p.name);
   if(index>=0){const key="Position "+(index+1)+" ("+ps.length+" players)",pr=position[key]||(position[key]={games:0,wins:0,points:0,red:0,green:0,blue:0,energy:0,kills:0});pr.games++;if(won)pr.wins++;pr.points+=Number(st.points)||0;if(Object.keys(breakdown).length)pr.sourceSamples=(pr.sourceSamples||0)+1;pr.red+=Number(breakdown.red??st.red_points)||0;pr.green+=Number(breakdown.green??st.green_points)||0;pr.blue+=Number(breakdown.blue??st.blue_points)||0;pr.energy+=Number(breakdown.energy??st.energy_points)||0;pr.kills+=Number(breakdown.kill??st.kill_points)||0;pr.respawn+=Number(breakdown.respawn??st.respawn_points??st.respawn_track_points)||0;pr.ability+=Number(breakdown.ability??breakdown.abilities??st.ability_points??st.abilities_points??st.ability_track_points)||0;}
   const control=String(p.initial_control||p.control||"").toLowerCase(),diff=control==="human"?"Human":String(p.difficulty||"Unknown").toUpperCase()+" AI";
   const drow=difficulty[diff]||(difficulty[diff]={played:0,wins:0,points:0,kills:0,respawns:0,red:0,green:0,blue:0});drow.played++;if(won)drow.wins++;if(Object.keys(breakdown).length)drow.sourceSamples=(drow.sourceSamples||0)+1;drow.points+=Number(st.points)||0;drow.kills+=Number(st.kill_track)||0;drow.respawns+=Number(st.respawn_track)||0;drow.red+=Number(breakdown.red??st.red_points)||0;drow.green+=Number(breakdown.green??st.green_points)||0;drow.blue+=Number(breakdown.blue??st.blue_points)||0;
   const label=control==="human"?"Human":String(p.profile||"Unknown")+" ("+String(p.difficulty||"unknown").toUpperCase()+")";
   const prow=personality[label]||(personality[label]={played:0,wins:0,points:0,kills:0,respawns:0,red:0,green:0,blue:0,energy:0,killPoints:0});prow.played++;if(won)prow.wins++;if(Object.keys(breakdown).length)prow.sourceSamples=(prow.sourceSamples||0)+1;prow.points+=Number(st.points)||0;prow.kills+=Number(st.kill_track)||0;prow.respawns+=Number(st.respawn_track)||0;prow.red+=Number(breakdown.red??st.red_points)||0;prow.green+=Number(breakdown.green??st.green_points)||0;prow.blue+=Number(breakdown.blue??st.blue_points)||0;prow.energy+=Number(breakdown.energy??st.energy_points)||0;prow.killPoints+=Number(breakdown.kill??st.kill_points)||0;prow.respawnPoints+=Number(breakdown.respawn??st.respawn_points??st.respawn_track_points)||0;prow.abilityPoints+=Number(breakdown.ability??breakdown.abilities??st.ability_points??st.abilities_points??st.ability_track_points)||0;
  });
  const times=Array.isArray(g.phase_timings)?g.phase_timings:(g.game_data?.phase_timings||[]);
  const groups=["Human","Hard AI","Medium AI","Easy AI"];
  const relevant=[{label:"Human",yes:ps.some(p=>String(p.initial_control||p.control||"").toLowerCase()==="human")},{label:"Hard AI",yes:ps.some(p=>String(p.difficulty||"").toLowerCase()==="hard")},{label:"Medium AI",yes:ps.some(p=>String(p.difficulty||"").toLowerCase()==="medium")},{label:"Easy AI",yes:ps.some(p=>String(p.difficulty||"").toLowerCase()==="easy")}].filter(x=>x.yes).map(x=>x.label);
  const playerGroup=new Map(ps.map(p=>[p.name,String(p.initial_control||p.control||"").toLowerCase()==="human"?"Human":String(p.difficulty||"Unknown").toUpperCase()+" AI"]));
  const plays=Array.isArray(g.card_plays)?g.card_plays:(g.game_data?.card_plays||[]);
  const executedActions=plays.filter(x=>x.status==="executed").length;
  const executionActionsByGroup={};plays.filter(x=>x.status==="executed").forEach(x=>{const group=playerGroup.get(String(x.player||""));if(group)executionActionsByGroup[group]=(executionActionsByGroup[group]||0)+1;});
  const perGamePhases={};
  times.forEach(t=>{const name=String(t.phase||"Unknown").replace(/_/g," ");const x=perGamePhases[name]||(perGamePhases[name]={total:0,samples:0});x.total+=Number(t.seconds)||0;x.samples++;});
  const decisions=Array.isArray(g.decision_timings)?g.decision_timings:(g.game_data?.decision_timings||[]);
  const playerDecisionStats={};
  decisions.forEach(d=>{const player=String(d.player||"").trim(),group=playerGroup.get(player);if(!group)return;const phaseName=String(d.phase||"Unknown").replace(/_/g," ");const key=group+"|"+phaseName;const x=playerDecisionStats[key]||(playerDecisionStats[key]={seconds:0,count:0});x.seconds+=Number(d.seconds)||0;if(String(d.decision||"").toLowerCase()!=="animation")x.count++;});
  const roundsPlayed=Math.max(0,Number(g.rounds_completed)||0);
  relevant.forEach(group=>{
   const groupPlayers=ps.filter(p=>playerGroup.get(p.name)===group).length;
   Object.entries(perGamePhases).forEach(([name,x])=>{const key=group+" · "+name,r=phase[key]||(phase[key]={total:0,games:0,rounds:0,actions:0,playerSeconds:0,playerActions:0,playerRoundSlots:0});r.total+=x.total;r.games++;r.rounds+=x.samples;if(name.toLowerCase().includes("execution")){r.actions+=executedActions;r.playerActions+=executionActionsByGroup[group]||0;}const d=playerDecisionStats[group+"|"+name];if(d){r.playerSeconds+=d.seconds;if(!name.toLowerCase().includes("execution"))r.playerActions+=d.count;}r.playerRoundSlots+=groupPlayers*x.samples;});
   const key=group+" · Full game",r=phase[key]||(phase[key]={total:0,games:0,rounds:0,actions:0,playerSeconds:0,playerActions:0,playerRoundSlots:0});r.total+=Number(g.duration_seconds)||0;r.games++;const groupDecisionRows=Object.entries(playerDecisionStats).filter(([k])=>k.startsWith(group+"|"));r.playerSeconds+=groupDecisionRows.reduce((n,[,v])=>n+v.seconds,0);r.playerActions+=groupDecisionRows.reduce((n,[,v])=>n+v.count,0);r.playerRoundSlots+=groupPlayers*roundsPlayed;
  });
  const finalPoints=new Map(ps.map(p=>[p.name,Number((standings.find(x=>x.player===p.name||x.name===p.name||String(x.color||"").toLowerCase()===String(p.color||"").toLowerCase())||{}).points)||0]));
  const winNames=new Set([winnerFor(g)]);
  const availabilitySeen=new Set(),availableCardsByRound=new Map(),playedSeen=new Set();
  const cardRecord=name=>cards[name]||(cards[name]={availableRounds:0,playedRounds:0,executed:0,respawn:0,outcomes:new Map()});
  const outcomeFor=(record,player)=>{const key=String(g.game_id||g.inserted_at||g.ended_at||"game")+"|"+player;if(!record.outcomes.has(key))record.outcomes.set(key,{selected:false,points:finalPoints.get(player),won:winNames.has(player)});return record.outcomes.get(key);};
  plays.forEach(play=>{
   const name=String(play.card||"Unknown").toUpperCase(),r=cardRecord(name);
   const player=String(play.player||"Unknown"),round=String(play.round??"");
   const key=player+"|"+round;
   if(play.available_card_counts&&typeof play.available_card_counts==="object"&&!availabilitySeen.has(key)){
    availabilitySeen.add(key);
    const available=new Set();
    Object.entries(play.available_card_counts).forEach(([card,count])=>{
     if(Number(count)>0){const cardName=String(card).toUpperCase();available.add(cardName);const cr=cardRecord(cardName);cr.availableRounds++;outcomeFor(cr,player);}
    });
    availableCardsByRound.set(key,available);
   }
   const cardKey=key+"|"+name;
   const status=String(play.status||"").toLowerCase();
   const wasSelected=play.selected===true||["planned","selected","executed","played","complete","completed"].includes(status);
   // Only count a selection when the same player-round has a matching availability snapshot.
   // This keeps the play-rate numerator within its measured opportunity denominator.
   if(wasSelected&&availableCardsByRound.get(key)?.has(name)){
    const outcome=outcomeFor(r,player);outcome.selected=true;
    if(!playedSeen.has(cardKey)){playedSeen.add(cardKey);r.playedRounds++;}
   }
   if(status==="executed"){r.executed++;if(play.used_for_respawn)r.respawn++;}
  });
 });
 const teamRows=Object.entries(team).sort((a,b)=>a[0].localeCompare(b[0])).map(([k,v])=>'<tr><td>'+esc(teamDisplayName(k))+'</td><td>'+avg(v.points,v.games)+'</td><td>'+v.games+'</td><td>'+v.wins+'</td><td>'+avg(100*v.wins,v.games)+'%</td><td>'+(v.sourceSamples?avg(v.red,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.green,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.blue,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.energy,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.kills,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.respawn,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.ability,v.sourceSamples):'—')+'</td></tr>').join("");
 html+=section("Team performance",teamRows?rowsTable(["Team","Ave points","Games played","Wins","Win rate","Ave points from red","Ave points from green","Ave points from blue","Ave points from energy","Ave points from kills","Ave points from respawn","Ave points from abilities"],teamRows):'<p class="muted">No team results available.</p>');
 const posRows=Object.entries(position).sort((a,b)=>a[0].localeCompare(b[0],undefined,{numeric:true})).map(([k,v])=>'<tr><td>'+esc(k)+'</td><td>'+avg(v.points,v.games)+'</td><td>'+v.games+'</td><td>'+v.wins+'</td><td>'+avg(100*v.wins,v.games)+'%</td><td>'+(v.sourceSamples?avg(v.red,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.green,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.blue,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.energy,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.kills,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.respawn,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.ability,v.sourceSamples):'—')+'</td></tr>').join("");
 html+=section("Starting position performance",posRows?rowsTable(["Position","Ave points","Games played","Wins","Win rate","Ave points from red","Ave points from green","Ave points from blue","Ave points from energy","Ave points from kills","Ave points from respawn","Ave points from abilities"],posRows):'<p class="muted">Starting-order information not recorded.</p>');
 const formatHMS=value=>{if(value==null||!Number.isFinite(Number(value)))return "—";let n=Math.max(0,Math.round(Number(value))),h=Math.floor(n/3600),m=Math.floor((n%3600)/60),s=n%60;return (h?h+" hr ":"")+(m?m+" min ":"")+(s+" sec")||"0 sec";};
 const timeRows=Object.entries(phase).sort((a,b)=>{const rank=x=>x[0].includes("Full game")?0:1;return rank(a)-rank(b)||a[0].localeCompare(b[0]);}).map(([k,v])=>{const execution=k.toLowerCase().includes("execution");return '<tr><td>'+esc(k)+'</td><td>'+formatHMS(avg(v.total,v.rounds))+'</td><td>'+(execution&&v.actions?formatHMS(avg(v.total,v.actions)):'—')+'</td><td>'+formatHMS(v.playerRoundSlots? v.playerSeconds/v.playerRoundSlots:null)+'</td><td>'+formatHMS(v.playerActions?v.playerSeconds/v.playerActions:null)+'</td><td>'+formatHMS(avg(v.total,v.games))+'</td></tr>';}).join("");
 html+=section("Time taken",'<p class="muted">Phase averages are grouped by game type; player averages include recorded decisions, AI planning, and animation time per player-round and per action. All durations use hours, minutes, and seconds.</p>'+rowsTable(["Phase (including full game)","Average per round","Average per action","Average per round per player","Average per action per player","Total time per game"],timeRows));
 const pRows=Object.entries(personality).concat(Object.entries(difficulty).map(([k,v])=>["Difficulty aggregate · "+k,v])).sort((a,b)=>a[0].localeCompare(b[0])).map(([k,v])=>'<tr><td>'+esc(k)+'</td><td>'+v.played+'</td><td>'+v.wins+'</td><td>'+avg(100*v.wins,v.played)+'%</td><td>'+avg(v.points,v.played)+'</td><td>'+avg(v.kills,v.played)+'</td><td>'+avg(v.respawns,v.played)+'</td><td>'+(v.sourceSamples?avg(v.red,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.green,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.blue,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.energy,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.killPoints,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.respawnPoints,v.sourceSamples):'—')+'</td><td>'+(v.sourceSamples?avg(v.abilityPoints,v.sourceSamples):'—')+'</td></tr>').join("");
 html+=section("AI personality",pRows?rowsTable(["Personality / human / difficulty aggregate","Played","Wins","Win rate","Ave points","Ave kills","Ave respawns","Ave points from red","Ave points from green","Ave points from blue","Ave points from energy","Ave points from kills","Ave points from respawn","Ave points from abilities"],pRows):'<p class="muted">No personality records available.</p>');
 const cardRows=Object.entries(cards).sort((a,b)=>a[0].localeCompare(b[0])).map(([k,v])=>{
  const outcomes=[...(v.outcomes||new Map()).values()],selected=outcomes.filter(x=>x.selected),notSelected=outcomes.filter(x=>!x.selected);
  const selectedWins=selected.filter(x=>x.won).length,otherWins=notSelected.filter(x=>x.won).length;
  const selectedScore=selected.reduce((n,x)=>n+(Number(x.points)||0),0),otherScore=notSelected.reduce((n,x)=>n+(Number(x.points)||0),0);
  const winAdv=selected.length&&notSelected.length?(100*selectedWins/selected.length-100*otherWins/notSelected.length):null;
  const scoreAdv=selected.length&&notSelected.length?(selectedScore/selected.length-otherScore/notSelected.length):null;
  const enough=selected.length>=20&&notSelected.length>=20;
  const imbalance=enough?Math.max(selected.length,notSelected.length)/Math.min(selected.length,notSelected.length):null;
  const sampleLabel=!enough?"Insufficient":imbalance>3?"Imbalanced":"Usable";
  const winImpact=!enough?"Not enough data":winAdv>=8?"Positive":winAdv<=-8?"Negative":"Neutral";
  const scoreImpact=!enough?"Not enough data":scoreAdv>=1.5?"Positive":scoreAdv<=-1.5?"Negative":"Neutral";
  return '<tr><td>'+esc(k)+'</td><td>'+(v.availableRounds?avg(100*v.playedRounds,v.availableRounds)+'%':'—')+'</td><td>'+v.playedRounds+'</td><td>'+(v.executed?avg(100*v.respawn,v.executed)+'%':'—')+'</td><td>'+selected.length+'</td><td>'+notSelected.length+'</td><td>'+sampleLabel+(imbalance!==null?' ('+imbalance.toFixed(1)+'×)':'')+'</td><td>'+(winAdv===null?'—':(winAdv>0?'+':'')+winAdv.toFixed(1)+' pp')+'</td><td>'+winImpact+'</td><td>'+(scoreAdv===null?'—':(scoreAdv>0?'+':'')+scoreAdv.toFixed(1))+'</td><td>'+scoreImpact+'</td></tr>';
 }).join("");
 html+=section("Card balance",'<p class="muted">Play rate = player-rounds where the card was selected ÷ player-rounds with a recorded availability snapshot showing that card. Selections without a matching availability record are excluded from play rate and selected/unselected comparisons. Respawn use = executed card assignments to units awaiting respawn. Win and score impacts compare player-games where the card was selected at least once against games where it was available but never selected; they are separate signals, not proof of causation. Each impact needs at least 20 selected and 20 unselected player-games. Samples with a greater than 3:1 size imbalance are flagged. Historical games without availability snapshots cannot contribute to these comparisons.</p>'+rowsTable(["Card","Play rate when available","Rounds selected","Respawn use","Games selected","Games not selected","Sample balance","Win-rate advantage","Win impact","Score advantage","Score impact"],cardRows||'<tr><td colspan="11">No card-use data recorded yet.</td></tr>'));
 $("statisticscontent").innerHTML=html;
}
async function loadStatistics(){
 const message=$("statisticsmessage");message.textContent="Loading up to 250 matching completed games…";
 const params=new URLSearchParams();
 const fields={board:"statsboard",players:"statsplayers",mode:"statsaitype",difficulty:"statsdifficulty",teams:"statsteams",from:"statsfrom",to:"statsto"};
 Object.entries(fields).forEach(([key,id])=>{const value=$(id)?.value||"";if(value)params.set(key,value);});
 try{const r=await fetch("/api/history?"+params.toString(),{cache:"no-store"}),j=await r.json();if(!r.ok)throw Error(j.error+(j.detail?" — "+j.detail:""));
 statisticsGames=j.games||[];populateStatisticsFilters(statisticsGames);renderStatistics(statisticsGames);
 message.textContent="Showing "+statisticsGames.length+" of up to 250 most recent completed games matching these filters.";
 }catch(e){message.textContent="Could not load statistics: "+e.message;}
}
function historyDate(v){if(!v)return '—';let d=new Date(v);return isNaN(d.getTime())?String(v):d.toLocaleString();}
function historyDuration(v){if(v==null)return '—';let n=Math.max(0,Math.round(Number(v)||0));return Math.floor(n/60)+'m '+(n%60)+'s';}
async function loadGameHistory(){ $('historymessage').textContent='Loading games…';$('historylist').innerHTML='';$('historydetail').innerHTML='<p class="muted">Select a game to see its results and statistics.</p>';try{let r=await fetch('/api/history',{cache:'no-store'}),j=await r.json();if(!r.ok)throw Error(j.error+(j.detail?' — '+j.detail:''));historyGames=j.games||[];renderHistoryOverview();$('historymessage').textContent=historyGames.length?'Showing '+historyGames.length+' most recent games.':'No completed games found.';$('historylist').innerHTML=historyGames.map(g=>'<button class="history-row '+(g.game_id===selectedHistoryGame?'selected':'')+'" onclick="showHistoryGame(\''+esc(g.game_id)+'\')"><strong>'+esc(String(g.board||'').toUpperCase())+' · '+esc(g.player_count)+' players</strong><small>'+esc(historyDate(g.ended_at||g.inserted_at))+'</small><small>'+esc(g.winner?teamDisplayName(g.winner):'No winner')+' · '+esc(historyDuration(g.duration_seconds))+' · '+esc(g.rounds_completed)+' rounds</small></button>').join('');if(historyGames.length){let g=historyGames.find(x=>x.game_id===selectedHistoryGame)||historyGames[0];showHistoryGame(g.game_id);}}catch(e){$('historymessage').textContent='Could not load game history: '+e.message;}}
function renderHistoryOverview(){const games=historyGames||[];const validDuration=games.map(g=>Number(g.duration_seconds)).filter(n=>Number.isFinite(n)&&n>=0);const validRounds=games.map(g=>Number(g.rounds_completed)).filter(n=>Number.isFinite(n)&&n>=0);const boards={},counts={},winners={};games.forEach(g=>{const board=String(g.board||'Unknown').toUpperCase();boards[board]=(boards[board]||0)+1;const count=String(g.player_count==null?'?':g.player_count);counts[count]=(counts[count]||0)+1;const winner=teamDisplayName(String(g.winner||'').trim());if(winner&&winner.toLowerCase()!=='none')winners[winner]=(winners[winner]||0)+1;});const ranked=o=>Object.entries(o).sort((a,b)=>b[1]-a[1]);const rows=(o)=>{const entries=ranked(o);return entries.length?entries.map(([k,v])=>'<div class="history-overview-row"><span>'+esc(k)+'</span><strong>'+v+'</strong></div>').join(''):'<span class="muted">No data yet</span>';};const avg=a=>a.length?a.reduce((s,n)=>s+n,0)/a.length:null;const duration=avg(validDuration);const rounds=avg(validRounds);const stats=[['Completed games',games.length],['Average duration',duration==null?'—':historyDuration(duration)],['Average rounds',rounds==null?'—':rounds.toFixed(1)]];$('historyoverview').innerHTML='<div class="history-overview-metrics">'+stats.map(([label,value])=>'<div class="history-overview-stat"><small>'+esc(label)+'</small><strong>'+esc(value)+'</strong></div>').join('')+'</div><div class="history-overview-breakdowns"><div class="history-overview-card"><h3>Games by board</h3>'+rows(boards)+'</div><div class="history-overview-card"><h3>Games by player count</h3>'+rows(counts)+'</div><div class="history-overview-card"><h3>Most frequent winners</h3>'+rows(winners)+'</div></div>';}
async function showHistoryGame(id){let g=historyGames.find(x=>x.game_id===id);if(!g)return;selectedHistoryGame=id;$('historylist').querySelectorAll('.history-row').forEach((el,i)=>el.classList.toggle('selected',historyGames[i]&&historyGames[i].game_id===id));try{const detailResponse=await fetch('/api/history?game_id='+encodeURIComponent(id),{cache:'no-store'});const detailData=await detailResponse.json();if(detailResponse.ok&&detailData.games&&detailData.games[0])g={...g,...detailData.games[0]};}catch(e){}if(selectedHistoryGame!==id)return;let players=g.players||[],standings=g.standings||[],cards=g.card_plays||[],decisions=g.decision_timings||[],phases=g.phase_timings||[],comments=g.comments||[];function table(rows,cols){if(!rows.length)return '<p class="muted">No data recorded.</p>';return '<table class="history-table"><thead><tr>'+cols.map(c=>'<th>'+esc(c[1])+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+cols.map(c=>'<td>'+esc(row[c[0]]==null?'—':(c[0]==='color'||c[0]==='player'||c[0]==='display_name'?displayTeamText(teamDisplayName(row[c[0]])):row[c[0]]))+'</td>').join('')+'</tr>').join('')+'</tbody></table>';}
const commentByColor=Object.fromEntries(comments.map(c=>[c.player_color,c]));const canEdit=activeGameId===id;const editablePlayers=canEdit?players.filter(p=>String(p.initial_control||p.control||'').toLowerCase()==='human'&&(!activeSeatToken||p.color===activeSeatColor)):[];const commentHtml=players.filter(p=>commentByColor[p.color]||editablePlayers.some(x=>x.color===p.color)).map(p=>{const c=commentByColor[p.color];const editable=editablePlayers.some(x=>x.color===p.color);return '<div class="history-comment" style="border:1px solid var(--line);border-radius:8px;padding:10px;margin:8px 0"><strong>'+esc(displayTeamText(p.display_name||p.name||'Player'))+' · '+esc(teamDisplayName(p.color))+'</strong>'+(editable?'<textarea id="gamecomment-'+esc(p.color)+'" maxlength="2000" placeholder="Optional comment about this game…" style="display:block;width:100%;min-height:76px;margin:8px 0;background:var(--panel2);color:var(--text);border:1px solid var(--line);border-radius:7px;padding:8px">'+esc(c?c.comment:'')+'</textarea><button class="header-button" onclick="saveGameComment(\''+esc(id)+'\',\''+esc(p.color)+'\')">Save comment</button> <small id="gamecommentstatus-'+esc(p.color)+'" class="muted"></small>':'<p style="white-space:pre-wrap;margin:6px 0">'+esc(c.comment)+'</p>')+'</div>';}).join('');const commentsSection='<h4>Player comments</h4>'+(commentHtml||'<p class="muted">'+(canEdit?'No human players are eligible to comment.':'No comments have been left.')+'</p>')+(canEdit&&editablePlayers.length?'<p class="muted">Comments are optional. You can edit or clear your own comment at any time while this game session is available.</p>':'');
let html='<h3>'+esc(String(g.board||'').toUpperCase())+' · '+esc(g.player_count)+' players</h3><div class="history-stats"><div class="history-stat"><small>Winner</small><strong>'+esc(g.winner?teamDisplayName(g.winner):'—')+'</strong></div><div class="history-stat"><small>Duration</small><strong>'+esc(historyDuration(g.duration_seconds))+'</strong></div><div class="history-stat"><small>Rounds</small><strong>'+esc(g.rounds_completed==null?'—':g.rounds_completed)+'</strong></div><div class="history-stat"><small>Started</small><strong style="font-size:12px">'+esc(historyDate(g.started_at))+'</strong></div></div><small class="muted">Game ID: '+esc(g.game_id)+'</small>'+commentsSection+'<h4>Players</h4>'+table(players,[['display_name','Player'],['color','Team'],['initial_control','Started as'],['final_control','Ended as'],['profile','AI profile']])+'<h4>Final standings</h4>'+table(standings,[['player','Player'],['color','Team'],['points','Points'],['energy','Energy'],['kill_track','Kills'],['respawn_track','Respawns']])+'<h4>Cards played ('+cards.length+')</h4>'+table(cards,[['round','Round'],['player','Player'],['action_number','Action'],['card','Card'],['unit','Unit'],['card_source','Source'],['status','Status']])+'<h4>Phase timings</h4>'+table(phases,[['round','Round'],['phase','Phase'],['seconds','Seconds']])+'<h4>Decision timings ('+decisions.length+')</h4>'+table(decisions,[['round','Round'],['phase','Phase'],['player','Player'],['decision','Decision'],['seconds','Seconds'],['controller_at_prompt','Controller']])+'<h4>Control changes</h4><pre>'+esc(displayTeamText(JSON.stringify(g.control_history||[],null,2)))+'</pre><h4>Game events</h4><pre>'+esc(displayTeamText(JSON.stringify(g.events||[],null,2)))+'</pre>';$('historydetail').innerHTML=html;}
async function saveGameComment(gameId,color){const field=$('gamecomment-'+color),status=$('gamecommentstatus-'+color);if(!field||activeGameId!==gameId)return;const button=field.parentElement.querySelector('button');if(button)button.disabled=true;if(status)status.textContent='Saving…';try{const response=await fetch(apiPath('/api/history/comment'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({player_color:color,comment:field.value})});const result=await response.json();if(!response.ok)throw new Error(result.error||'Comment could not be saved.');if(status)status.textContent=field.value.trim()?'Saved.':'Comment cleared.';await showHistoryGame(gameId);}catch(error){if(status)status.textContent=error.message||'Could not save comment.';if(button)button.disabled=false;}}
const manualPages=['BookCover',...Array.from({length:13},(_,i)=>'BookPage'+(i+1)),'BookPageCards','BookBack'];let manualIndex=0;
function showManualPage(){const n=manualPages[manualIndex];$('manualpage').src='/manual/'+n+'.webp';$('manualpagecount').textContent=n==='BookCover'?'Cover':n==='BookBack'?'Back cover':n==='BookPageCards'?'Card reference':`Page ${manualIndex} of 13`;}
function openInstructions(){manualIndex=0;showManualPage();$('manualviewer').classList.remove('hidden');}
function closeInstructions(){$('manualviewer').classList.add('hidden');}
function openContact(){$('contactmodal').classList.remove('hidden');$('contactstatus').textContent='';$('contactname').focus();}
function closeContact(){$('contactmodal').classList.add('hidden');}
async function sendContact(event){event.preventDefault();const button=$('contactsubmit'),status=$('contactstatus');const payload={name:$('contactname').value.trim(),email:$('contactemail').value.trim(),message:$('contactmessage').value.trim(),website:$('contactwebsite').value};if(!payload.name||!payload.message){status.textContent='Please provide your name and message.';return;}if(payload.email&&!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(payload.email)){status.textContent='Please enter a valid email address or leave it blank.';return;}button.disabled=true;status.textContent='Sending…';try{const response=await fetch('/api/contact',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const result=await response.json();if(!response.ok)throw new Error(result.error||'Message could not be sent.');status.textContent='Your message has been sent. Thank you!';$('contactform').reset();}catch(error){status.textContent=error.message||'Message could not be sent. Please try again later.';}finally{button.disabled=false;}}
function manualMove(d){manualIndex=(manualIndex+d+manualPages.length)%manualPages.length;showManualPage();}
const $=id=>document.getElementById(id);let diagnosticsExpanded=false;function toggleDiagnostics(){diagnosticsExpanded=!diagnosticsExpanded;$('planningperf').classList.toggle('hidden',!diagnosticsExpanded);$('diagnosticstoggle').textContent=diagnosticsExpanded?'Show less':'Show more';}
const colors={blue:'#397ec2',red:'#d4514c',yellow:'#d2b48c',green:'#48a66b',orange:'#8b5a2b',white:'#d7dde4'};
function esc(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function particlePath(ax,ay,bx,by,index,seed){
 const dx=bx-ax,dy=by-ay,len=Math.hypot(dx,dy)||1,nx=-dy/len,ny=dx/len;
 let h=2166136261;for(const ch of String(seed||'shot')){h^=ch.charCodeAt(0);h=Math.imul(h,16777619);}
 h^=(index+1)*2654435761;h=Math.imul(h^(h>>>16),2246822519);h^=h>>>13;
 const unit=(h>>>0)/4294967295,sign=(unit<.5?-1:1),spread=14+((h>>>8)%31);
 const mid=sign*spread*.38,end=sign*spread;
 return {mx:(ax+bx)/2+nx*mid,my:(ay+by)/2+ny*mid,ex:bx+nx*end,ey:by+ny*end};
}
const allColors=['blue','red','white','orange','yellow','green'];
const profileLabels={random:'Easy Random',aggressive:'Easy Aggressive',strategic:'Easy Strategic',balanced:'Easy Balanced',specialist:'Easy Specialist',defensive:'Easy Defensive',opportunistic:'Easy Opportunistic','energy efficient':'Easy Energy Efficient',ledger_normal:'Medium Baseline',ledger_rusher:'Medium Rusher',ledger_turtle:'Medium Turtle',ledger_banker:'Medium Banker',ledger_zone_holder:'Medium Zone Holder',ledger_demolitionist:'Medium Demolitionist',hard_normal:'Hard Tactician',hard_rusher:'Hard Executioner',hard_turtle:'Hard Fortress',hard_banker:'Hard Conservator',hard_zone_holder:'Hard Sentinel',hard_demolitionist:'Hard Blastmaster'};
function profileDisplayName(key){return profileLabels[key]||String(key||'').replace(/^ledger_/,'').replace(/_/g,' ');}
const abilityColors={STAMINA:'#ef4444',ACCURACY:'#22c55e',SNEAKY:'#f59e0b',SMART:'#4f46e5',FAST:'#ffe000',DODGE:'#d946ef'};
const boardOrder=['keep','bloom','whirl','tree','funnel','spark'];
const teamLabel={blue:'Blue',red:'Red',white:'White',orange:'Brown',yellow:'Tan',green:'Green'};
function teamDisplayName(color){const key=String(color||'').toLowerCase();return teamLabel[key]||String(color||'Team');}
function displayTeamText(value){return String(value??'').replace(/\bYellow\b/gi,'Tan').replace(/\bOrange\b/gi,'Brown');}
const logoName={orange:'brown',yellow:'tan'};
const teamCombos={
 bloom:{2:[['blue','green'],['orange','white'],['red','yellow']],3:[['red','orange','green'],['white','blue','yellow']],4:[['red','blue','yellow','green'],['blue','orange','green','white'],['orange','yellow','white','red']],5:[['red','blue','orange','yellow','green'],['red','blue','orange','yellow','white'],['red','blue','orange','green','white'],['red','blue','yellow','green','white'],['red','orange','yellow','green','white'],['blue','orange','yellow','green','white']],6:[['blue','red','white','orange','yellow','green']]},
 spark:{3:[['red','orange','green'],['white','blue','yellow']]},
 keep:{2:[['blue','green'],['orange','white'],['red','yellow'],['red','green'],['blue','yellow']],4:[['red','blue','yellow','green']]},
 funnel:{3:[['red','orange','green'],['white','blue','yellow']],5:[['red','blue','orange','yellow','green'],['red','blue','orange','yellow','white'],['red','blue','orange','green','white'],['red','blue','yellow','green','white'],['red','orange','yellow','green','white'],['blue','orange','yellow','green','white']],6:[['blue','red','white','orange','yellow','green']]},
 whirl:{2:[['red','orange'],['blue','yellow'],['orange','green'],['yellow','white'],['green','red'],['white','blue']],3:[['red','orange','green'],['white','blue','yellow']]},
 tree:{2:[['white','green'],['red','yellow'],['blue','orange']]}
};
let selectedBoardIndex=1,selectedPlayerCount=2,selectedComboIndex=0,playerMode='human-ai';
function boardName(){return boardOrder[selectedBoardIndex];}
function availableCounts(){return Object.keys(teamCombos[boardName()]||{}).map(Number).sort((a,b)=>a-b);}
function currentCombos(){return (teamCombos[boardName()]||{})[selectedPlayerCount]||[];}
function applyCombination(){
 const combos=currentCombos();if(!combos.length)return;
 selectedComboIndex=(selectedComboIndex+combos.length)%combos.length;
 const chosen=combos[selectedComboIndex];
 const humanColor=playerMode==='human-ai'?chosen[Math.floor(Math.random()*chosen.length)]:null;
 for(let i=0;i<allColors.length;i++){
  const color=allColors[i],on=chosen.includes(color),idx=i;
  const enabled=$('enabled'+idx);if(enabled)enabled.checked=on;
  if(enabled){$('control'+idx).checked=playerMode==='human-only'?false:(color!==humanColor);toggleSeat(idx);}
 }
 $('selectedplayercount').textContent=`${selectedPlayerCount} PLAYER${selectedPlayerCount===1?'':'S'}`;
 $('selectedcombination').innerHTML=chosen.map(c=>'<img src="'+teamLogoPath(c)+'" alt="'+teamLabel[c]+'" title="'+teamLabel[c]+'">').join('');
}
function updateBoardRecommendation(){
 const b=boardName();$('boardsetup').value=b;
 $('selectedboardname').textContent=b.toUpperCase();
 const counts=availableCounts();if(!counts.includes(selectedPlayerCount))selectedPlayerCount=counts[0];
 selectedComboIndex=0;applyCombination();
}
function rotateBoard(direction){
 selectedBoardIndex=(selectedBoardIndex+direction+boardOrder.length)%boardOrder.length;
 selectedPlayerCount=availableCounts()[0];selectedComboIndex=0;
 updateBoardRecommendation();loadSetupPreview();
}
function changePlayerCount(direction){
 const counts=availableCounts();let i=counts.indexOf(selectedPlayerCount);
 selectedPlayerCount=counts[(i+direction+counts.length)%counts.length];selectedComboIndex=0;applyCombination();
}
function changeCombination(direction){
 const combos=currentCombos();if(!combos.length)return;
 selectedComboIndex=(selectedComboIndex+direction+combos.length)%combos.length;applyCombination();
}
function setPlayerMode(mode){
 playerMode=mode==='human-only'?'human-only':'human-ai';
 $('mode-human-ai').classList.toggle('active',playerMode==='human-ai');
 $('mode-human-only').classList.toggle('active',playerMode==='human-only');
 applyCombination();
}
const easyProfiles=[
 ['random','Easy Random'],['aggressive','Easy Aggressive'],['strategic','Easy Strategic'],['balanced','Easy Balanced'],
 ['specialist','Easy Specialist'],['defensive','Easy Defensive'],['opportunistic','Easy Opportunistic'],
 ['energy efficient','Easy Energy Efficient']
];
const mediumProfiles=[
 ['random','Medium Random'],['ledger_normal','Medium Baseline'],['ledger_rusher','Medium Rusher'],['ledger_turtle','Medium Turtle'],
 ['ledger_banker','Medium Banker'],['ledger_zone_holder','Medium Zone Holder'],['ledger_demolitionist','Medium Demolitionist']
];
const hardProfiles=[['random','Hard Random'],['hard_normal','Hard Tactician'],['hard_rusher','Hard Executioner'],['hard_turtle','Hard Fortress'],['hard_banker','Hard Conservator'],['hard_zone_holder','Hard Sentinel'],['hard_demolitionist','Hard Blastmaster']];
function profileChoices(selected,difficulty){
 let list=difficulty==='mixed'?[...easyProfiles.filter(x=>x[0]!=='random'),...mediumProfiles.filter(x=>x[0]!=='random'),...hardProfiles.filter(x=>x[0]!=='random')]:(difficulty==='hard'?hardProfiles:(difficulty==='medium'?mediumProfiles:easyProfiles));
 return list.map(([v,label])=>v==='random'?`<option value="random" ${v===selected?'selected':''}><i>Random</i></option>`:`<option value="${v}" ${v===selected?'selected':''}>${label}</option>`).join('');
}
let setupLayoutCache={};
async function loadSetupPreview(){
 const board=$('boardsetup').value;
 $('setupboardpreview').src='/setup-boards/'+board+'.webp';
 let data=setupLayoutCache[board];
 if(!data){let r=await fetch('/api/board-preview?board='+encodeURIComponent(board),{cache:'no-store'});if(!r.ok)return;data=await r.json();setupLayoutCache[board]=data;}
}

function buildSetupRows(){
 selectedBoardIndex=Math.floor(Math.random()*boardOrder.length);
 const initialCounts=availableCounts();selectedPlayerCount=initialCounts[Math.floor(Math.random()*initialCounts.length)];
 selectedComboIndex=Math.floor(Math.random()*Math.max(1,currentCombos().length));
 let root=$('setuprows'),rows='';
 const controls=['human','ai','ai','ai','ai','ai'];
 const seatOrder=Array.from({length:6},(_,i)=>i).sort(()=>Math.random()-.5);
 for(const i of seatOrder){
  let color=allColors[i],ctl=controls[i],prof='random',logo=logoName[color]||color;
  rows+=`<div class="setup-seat" id="seat-${color}" style="--team:${colors[color]}">
   <img class="team-banner" src="/assets/team_banners/${logo}.webp" alt="${teamLabel[color]} team banner">
   <div class="seat-control-group">
    <div class="seat-control-label">TEAM STATUS</div>
    <div class="segmented-control" role="group" aria-label="Team status">
     <button type="button" id="enabled-off-${i}" class="segment-option active" onclick="setSeatOption(${i},'enabled',false)">Off</button>
     <button type="button" id="enabled-on-${i}" class="segment-option" onclick="setSeatOption(${i},'enabled',true)">On</button>
    </div>
    <input type="checkbox" id="enabled${i}" hidden onchange="toggleSeat(${i})">
   </div>
   <div class="seat-control-group">
    <div class="seat-control-label">PLAYER TYPE</div>
    <div class="segmented-control" role="group" aria-label="Player type">
     <button type="button" id="control-human-${i}" class="segment-option active" onclick="setSeatOption(${i},'control',false)">Human</button>
     <button type="button" id="control-ai-${i}" class="segment-option" onclick="setSeatOption(${i},'control',true)">AI</button>
    </div>
    <input type="checkbox" id="control${i}" ${ctl==='ai'?'checked':''} hidden onchange="toggleProfile(${i})">
   </div>
   <div class="seat-control-group difficulty-group" id="difficultywrap${i}">
    <div class="seat-control-label">AI DIFFICULTY</div>
    <div class="segmented-control three-way" role="group" aria-label="AI difficulty">
     <button type="button" id="difficulty-easy-${i}" class="segment-option" onclick="setSeatOption(${i},'difficulty','easy')">Easy</button>
     <button type="button" id="difficulty-medium-${i}" class="segment-option active" onclick="setSeatOption(${i},'difficulty','medium')">Medium</button>
     <button type="button" id="difficulty-hard-${i}" class="segment-option" onclick="setSeatOption(${i},'difficulty','hard')">Hard</button>
    </div>
    <input type="checkbox" id="difficulty${i}" checked hidden onchange="updateSeatProfiles(${i})">
    <input type="checkbox" id="harddifficulty${i}" hidden onchange="updateSeatProfiles(${i})">
   </div>
   <div class="field profile-field" id="profilewrap${i}"><input id="humanname${i}" type="text" value="human" maxlength="24" aria-label="Human player name"><select id="profile${i}" style="display:none">${profileChoices(prof,'medium')}</select></div>
  </div>`;
 }
 root.innerHTML=rows;for(let i=0;i<6;i++)toggleSeat(i);
 $('mode-human-ai').classList.toggle('active',playerMode==='human-ai');$('mode-human-only').classList.toggle('active',playerMode==='human-only');
 $('seed').value=String(Math.floor(Math.random()*900000000)+100000000);
 updateBoardRecommendation();loadSetupPreview();
}
function seatDifficulty(i){return $('harddifficulty'+i).checked?'hard':($('difficulty'+i).checked?'medium':'easy');}
function updateSeatProfiles(i){let el=$('profile'+i);if(!el)return;let old=el.value;el.innerHTML=profileChoices(old,seatDifficulty(i));if(![...el.options].some(o=>o.value===old))el.value='random';}
function refreshSeatControls(i){
 const on=$('enabled'+i).checked,ai=$('control'+i).checked,difficulty=seatDifficulty(i);
 $('seat-'+allColors[i]).style.opacity=on?'1':'.55';
 $('enabled-off-'+i).classList.toggle('active',!on);$('enabled-on-'+i).classList.toggle('active',on);
 $('control-human-'+i).classList.toggle('active',!ai);$('control-ai-'+i).classList.toggle('active',ai);
 $('difficulty-easy-'+i).classList.toggle('active',difficulty==='easy');$('difficulty-medium-'+i).classList.toggle('active',difficulty==='medium');$('difficulty-hard-'+i).classList.toggle('active',difficulty==='hard');
 $('control-human-'+i).disabled=!on;$('control-ai-'+i).disabled=!on;
 $('difficulty-easy-'+i).disabled=!on||!ai;$('difficulty-medium-'+i).disabled=!on||!ai;$('difficulty-hard-'+i).disabled=!on||!ai;
 $('difficultywrap'+i).style.display=ai?'':'none';
 $('profile'+i).disabled=!on||!ai;$('humanname'+i).disabled=!on||ai;
 $('profile'+i).style.display=ai?'':'none';$('humanname'+i).style.display=ai?'none':'';
 $('profilewrap'+i).style.display=ai?'':'none';$('profilewrap'+i).style.opacity=on?'1':'.45';
}
function setSeatOption(i,kind,value){
 if(kind==='enabled')$('enabled'+i).checked=!!value;
 else if(kind==='control')$('control'+i).checked=!!value;
 else if(kind==='difficulty'){$('difficulty'+i).checked=value==='medium';$('harddifficulty'+i).checked=value==='hard';updateSeatProfiles(i);}
 if(kind==='control')toggleProfile(i);else toggleSeat(i);
}
function toggleSeat(i){refreshSeatControls(i);}
function toggleProfile(i){refreshSeatControls(i);}
async function startGame(){
 let players=[];
 for(let i=0;i<6;i++){
  if(!$('enabled'+i).checked)continue;
  players.push({color:allColors[i],control:$('control'+i).checked?'ai':'human',difficulty:seatDifficulty(i),profile:$('profile'+i).value,player_name:$('control'+i).checked?'':($('humanname'+i).value.trim()||'human')});
 }
 let n=players.length,colorsUsed=players.map(p=>p.color);
 if(n<2||n>6){$('setupmsg').textContent='Turn on between 2 and 6 players.';return;}
 let faster_movement=false;
 // Load the selected board's artwork mirror map before the live renderer starts.
 if(!setupLayoutCache[$('boardsetup').value]){
  let previewResponse=await fetch('/api/board-preview?board='+encodeURIComponent($('boardsetup').value),{cache:'no-store'});
  if(!previewResponse.ok){$('setupmsg').textContent='Could not load board artwork mapping.';return;}
  setupLayoutCache[$('boardsetup').value]=await previewResponse.json();
 }
 $('setupmsg').textContent='Starting game…';
 let r=await fetch('/api/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({players,board:$('boardsetup').value,faster_movement,seed:Number($('seed').value)||20261204,auto_execute:true})});
 let j=await r.json();if(!r.ok){$('setupmsg').textContent=j.error||'Could not start game.';return;}activeGameId=j.game_id||'';activeSeatToken=j.seat_token||'';activeSeatColor=j.seat_color||'';activeRoomCode=j.room_code||'';saveGameSession();
 if(j.room_code){$('hostroomcode').textContent=j.room_code;$('hostplayername').value=players.find(p=>p.color===j.seat_color)?.player_name||'';$('hostroommodal').classList.remove('hidden');}
 $('setup').classList.add('hidden');$('gameui').classList.remove('hidden');$('newgame').style.display='';
 $('gamesubtitle').textContent=players.map(p=>`${teamLabel[p.color]||p.color} ${p.control==='human'?'Human':((p.profile==='random'?'Random':(profileLabels[p.profile]||p.profile.replace(/^ledger_/,'').replaceAll('_',' '))))}`).join(' · ')+(players.every(p=>p.control==='ai')?' · SPECTATOR MODE':'')+' · '+(faster_movement?' · Faster movement':'');
 poll();
}
buildSetupRows();
function renderBoard(s){const svg=$('board');let vis=s.visual;if(s.phase==='PLANNING'||s.prompt?.kind==='plan')vis=null;const actionCardColors={STEP:'#e000d8',WALK:'#e53935',RUN:'#f2d21b',DIVE:'#f28c28',MOVE_AND_SHOOT:'#8b5cf6',SHOOT_AND_MOVE:'#808000',SHOOT:'#16a34a',QUICK_SHOT:'#0d9488',GRENADE:'#14532d'};const shotCard=String(vis?.action_card||s.execution_card?.action_card||'SHOOT').toUpperCase().trim().replaceAll(' ','_').replaceAll('-','_');const actionLineColor=String(vis?.action_color||s.execution_card?.action_color||actionCardColors[shotCard]||'#16a34a');let cells=s.board.cells;const boardKey=($('boardsetup')?.value||'keep').toLowerCase();const board1=['spark','funnel','tree'].includes(boardKey);const artworkUrl=board1?'/artwork/board1.webp':'/artwork/board2.webp';
 // Board artwork is 2048x2048. This affine mapping is fitted to the numbered
 // 115-space hex-center coordinates supplied with the board artwork.
 const scale=83.7;
 const rawXq=(q,r)=>board1?(881.547-125.576*q-0.0204*r):(881.547-125.556*q-125.576*r);
 const rawYr=(q,r)=>board1?(1146.887-72.448*q-144.95*r):(1146.887+72.502*q-72.448*r);
 // Starts, scoring, units and actions stay in the common Keep gameplay coordinates.
 // Only obstacle artwork (walls/barrels) receives each board's independent transform.
 const previewLayout=setupLayoutCache[boardKey]||{};
 const Xq=(q,r)=>rawXq(q,r), Yr=(q,r)=>rawYr(q,r);
 const X=x=>x,Y=y=>y;const boardAccent=({bloom:'#f28c28',funnel:'#f28c28',spark:'#8b5cf6',whirl:'#8b5cf6',tree:'#18a6a6',keep:'#18a6a6'})[boardKey]||'#18a6a6';let out=`<image href="${artworkUrl}" x="0" y="0" width="2048" height="2048" preserveAspectRatio="none"/>`+'<defs><marker id="shotArrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto" markerUnits="strokeWidth"><path d="M0,0 L0,6 L7,3 z" fill="context-stroke"/></marker><marker id="moveArrow" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto" markerUnits="strokeWidth"><path d="M0,0 L0,10 L10,5 z" fill="context-stroke"/></marker><marker id="grenadeArrow" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto" markerUnits="strokeWidth"><path d="M0,0 L0,10 L10,5 z" fill="#14532d"/></marker></defs>';const movePrompt=s.prompt&&s.prompt.kind==='move'?s.prompt.data:null;const movePaths=movePrompt?movePrompt.paths:[];const destinations=new Set(movePaths.filter(p=>p.length).map(p=>p[p.length-1].join(',')));const respawnPrompt=s.prompt&&s.prompt.kind==='respawn'?s.prompt.data:null;const respawnCells=new Set((respawnPrompt?.spaces||[]).map(p=>p.join(',')));const grenadePrompt=s.prompt&&s.prompt.kind==='grenade'?s.prompt.data:null;const grenadeCells=new Set((grenadePrompt?.positions||[]).map(p=>p.join(',')));const grenadeChoice=grenadePrompt&&window.grenadePreview?window.grenadePreview:null;for(const [q,r] of cells){let x=X(Xq(q,r)),y=Y(Yr(q,r)),sc=s.board.scoring[`${q},${r}`],bar=s.board.barrels.some(v=>{const [bq,br]=v.split(',').map(Number);return bq===q&&br===r;}),key=`${q},${r}`,valid=destinations.has(key),grenadeValid=grenadeCells.has(key);let respawnValid=respawnCells.has(key);let cl='hex'+(sc?' scoring-'+sc.toLowerCase():'')+(bar?' barrel':'')+((valid||grenadeValid||respawnValid)?' valid':'')+(respawnValid?' respawn-valid':'');let click=valid?` onclick="chooseMoveAt(${q},${r})"`:respawnValid?` onclick="chooseRespawnAt(${q},${r})"`:grenadeValid?` onclick="chooseGrenadeAt(${q},${r})"`:'';out+=`<polygon class="${cl}" data-pos="${key}"${click} points="${Array.from({length:6},(_,i)=>`${x+scale*.99*Math.cos(Math.PI/3*i)},${y+scale*.99*Math.sin(Math.PI/3*i)}`).join(' ')}"><title>${key}${sc?' · scoring '+sc:''}${bar?' · barrel':''}${valid?' · legal destination':''}</title></polygon>`;if(bar){const barrelSize=scale*2.16;out+=`<image class="board-barrel" href="/assets/Barrel.png" x="${x-barrelSize/2}" y="${y-2-barrelSize/2}" width="${barrelSize}" height="${barrelSize}" preserveAspectRatio="xMidYMid meet" pointer-events="none"/>`;}}
 // Draw fixed wall edges between neighboring hexes.
 for(const edge of (s.board.walls||[])){let a=edge[0],b=edge[1],ax=X(Xq(a[0],a[1])),ay=Y(Yr(a[0],a[1])),bx=X(Xq(b[0],b[1])),by=Y(Yr(b[0],b[1]));let mx=(ax+bx)/2,my=(ay+by)/2,dx=bx-ax,dy=by-ay,len=Math.hypot(dx,dy)||1,nx=-dy/len,ny=dx/len;out+=`<line class="wallline wall-outline" style="stroke:#fff;stroke-width:32" x1="${mx+nx*scale*.50}" y1="${my+ny*scale*.50-2}" x2="${mx-nx*scale*.50}" y2="${my-ny*scale*.50-2}"/><line class="wallline" style="stroke:${boardAccent}" x1="${mx+nx*scale*.50}" y1="${my+ny*scale*.50-2}" x2="${mx-nx*scale*.50}" y2="${my-ny*scale*.50-2}"/>`;}
  for(const item of (s.board.perimeter_walls||[])){const [q,r]=item[0];let edge=Number(item[1])%6;if(boardKey==='spark')edge=(edge+3)%6;const cx=X(rawXq(q,r)),cy=Y(rawYr(q,r)),ang=i=>Math.PI/3*i;const x1=cx+scale*.99*Math.cos(ang(edge)),y1=cy+scale*.99*Math.sin(ang(edge)),x2=cx+scale*.99*Math.cos(ang((edge+1)%6)),y2=cy+scale*.99*Math.sin(ang((edge+1)%6));out+=`<line class="wallline wall-outline" style="stroke:#fff;stroke-width:32" x1="${x1}" y1="${y1-2}" x2="${x2}" y2="${y2-2}"/><line class="wallline" style="stroke:${boardAccent}" x1="${x1}" y1="${y1-2}" x2="${x2}" y2="${y2-2}"/>`; }
 // Motion paths are drawn before unit tokens so the moving unit/grenade travels above its arrow.
 if(vis&&vis.kind==='move'&&Array.isArray(vis.path)&&vis.path.length>1){const pts=vis.path.map(pos=>[X(Xq(pos[0],pos[1])),Y(Yr(pos[0],pos[1]))]);const moveColors={STEP:'#e000d8',WALK:'#e53935',RUN:'#f2d21b',DIVE:'#f28c28',MOVE_AND_SHOOT:'#8b5cf6',SHOOT_AND_MOVE:'#808000'};const mc=moveColors[String(vis.action_card||'').toUpperCase()]||'#e53935';out+=`<polyline class="actionline move-action-line" points="${pts.map(pt=>pt.join(',')).join(' ')}" style="stroke:${mc}!important;stroke-width:11px;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:none" fill="none"/>`;}
 if(vis&&vis.kind==='grenade'&&['throw','flight'].includes(vis.stage)&&vis.from&&vis.to){const a=vis.from,b=vis.to,ax=X(Xq(a[0],a[1])),ay=Y(Yr(a[0],a[1])),bx=X(Xq(b[0],b[1])),by=Y(Yr(b[0],b[1]));out+=`<line class="actionline grenade-ray" x1="${ax}" y1="${ay}" x2="${bx}" y2="${by}" stroke="${actionLineColor}" marker-end="url(#shotArrow)"/>`;}
 if(vis&&vis.kind==='grenade'&&['trails','mark_targets','target','die','result'].includes(vis.stage)&&vis.at&&Array.isArray(vis.targets)){const [gq,gr]=vis.at,gx=X(Xq(gq,gr)),gy=Y(Yr(gq,gr));for(const t of vis.targets){const [tq,tr]=t.pos,tx=X(Xq(tq,tr)),ty=Y(Yr(tq,tr));out+=`<line class="actionline grenade-ray" x1="${gx}" y1="${gy}" x2="${tx}" y2="${ty}" stroke="${actionLineColor}" marker-end="url(#shotArrow)"/>`;}}
 // Live unit tiles are cropped to the finished 1-inch chit (bleed removed).
 // Unit clicks are enabled only when a current game prompt needs a unit choice.
 const shotPrompt=s.prompt&&s.prompt.kind==='shot'?s.prompt.data:null;
 const targetKeys=new Set();
 const unitSize=scale*1.42;
 if(vis&&vis.target_key)targetKeys.add(String(vis.target_key));
 if(vis&&vis.target&&!(vis.kind==='grenade'&&(vis.resolved_targets||[]).includes(String(vis.target))))targetKeys.add(String(vis.target));
 
 if(vis&&vis.kind==='grenade'&&vis.show_targets&&vis.target)targetKeys.add(String(vis.target));
 for(const p of s.players)for(const u of p.units){
  const movingThisUnit=!!(vis&&vis.kind==='move'&&vis.player===p.name&&Number(vis.unit)===Number(u.number)&&Array.isArray(vis.path)&&vis.path.length>1);
  if(!u.position&&!movingThisUnit)continue;
  const renderPosition=movingThisUnit?vis.path[0]:u.position;
  let [q,r]=renderPosition,x=X(Xq(q,r)),y=Y(Yr(q,r));
  let same=s.players.flatMap(pp=>pp.units.map(uu=>({...uu,color:pp.color,owner:pp.name}))).filter(uu=>uu.position&&uu.position[0]===q&&uu.position[1]===r);
  let idx=same.findIndex(uu=>uu.owner===p.name&&uu.number===u.number);
  let ang=2*Math.PI*idx/Math.max(1,same.length),ox=same.length>1?Math.cos(ang)*scale*.10:0,oy=same.length>1?Math.sin(ang)*scale*.10:0;
  let teamKey=({yellow:'tan',orange:'brown'}[String(p.color).toLowerCase()]||String(p.color).toLowerCase());
  let unitUrl=`/assets/unit_chits/${teamKey}_${u.number}.webp`;
  let shotIndex=shotPrompt?shotPrompt.targets.findIndex(t=>t.player===p.name&&t.unit===u.number):-1;
  let unitClick=shotIndex>=0?`chooseShotAt('${esc(p.name)}',${u.number})`:'';
  let clickAttr=unitClick?` onclick="${unitClick}" style="cursor:pointer"`:' pointer-events="none"';
  // Start movement from a JavaScript clock when the SVG is inserted.
  // SMIL's document timeline may already be hundreds of seconds old.
  let motionData='';
  if(movingThisUnit){
   const motionCenters=vis.path.map(pos=>[X(Xq(pos[0],pos[1]))+ox,Y(Yr(pos[0],pos[1]))+oy]);
   motionData=` data-motion-points="${motionCenters.map(pt=>pt.map(v=>v.toFixed(2)).join(',')).join(';')}"`;
  }
  out+=`<g class="unit-motion"${motionData}><image class="unit-chit" href="${unitUrl}" x="${x+ox-unitSize/2}" y="${y+oy-unitSize/2}" width="${unitSize}" height="${unitSize}" preserveAspectRatio="xMidYMid meet"${clickAttr}/>`;
  let ability=String(u.ability||'').toUpperCase(),ring=abilityColors[ability];
  if(ring)out+=`<circle class="abilityring" cx="${x+ox}" cy="${y+oy}" r="${unitSize*.53}" stroke="${ring}" pointer-events="none"/>`;
  if(targetKeys.has(`${p.name}:${u.number}`)){
   let targetSize=unitSize*.47;
   out+=`<image class="target-marker" href="/assets/target_marker.png" x="${x+ox-targetSize/2}" y="${y+oy-targetSize/2}" width="${targetSize}" height="${targetSize}" preserveAspectRatio="xMidYMid meet" pointer-events="none"/>`;
  }
  if(shotIndex>=0)out+=`<circle class="shot-candidate-ring" cx="${x+ox}" cy="${y+oy}" r="${unitSize*.60}" pointer-events="none"/>`;
  out+=`</g>`;
 }
 // Temporary action symbols are anchored above the acting unit rather than written as text.
 if(vis && vis.kind==='symbol' && Array.isArray(vis.actor_at) && Array.isArray(vis.symbols)){
  const [sq,sr]=vis.actor_at,sx=X(Xq(sq,sr)),sy=Y(Yr(sq,sr)),sz=unitSize*1.36;
  const smartSrc='/assets/ui/gain_energy_smart.webp',baseSymbols=vis.symbols.filter(src=>src!==smartSrc);
  const shown=baseSymbols.length?baseSymbols:vis.symbols;
  const baseIconW=sz*.76,iconW=baseIconW*1.5,spacing=iconW*.62,startX=sx-(shown.length-1)*spacing/2;
  shown.forEach((src,i)=>{const ix=startX+i*spacing,fw=iconW,fh=iconW,sw=baseIconW*.5,sh=baseIconW*.5,fromX=sx-sw/2,fromY=sy-sh/2,toX=ix-fw/2,toY=sy-unitSize*1.55;out+=`<image class="action-symbol" href="${src}" x="${fromX}" y="${fromY}" width="${sw}" height="${sh}" data-js-anim="1" data-anim-duration="1000" data-anim-x="${fromX},${toX}" data-anim-y="${fromY},${toY}" data-anim-width="${sw},${fw}" data-anim-height="${sh},${fh}" preserveAspectRatio="xMidYMid meet" pointer-events="none"/>`;});
  if(vis.symbols.includes(smartSrc)){
   const ix=startX+(shown.length-1)*spacing;
   const fw=iconW*.56,sw=baseIconW*.56*.5,fx=sx-sw/2,fy=sy-sw/2,tx=ix+iconW*.18;out+=`<image class="action-symbol-overlay" href="${smartSrc}" x="${fx}" y="${fy}" width="${sw}" height="${sw}" data-js-anim="1" data-anim-duration="1000" data-anim-x="${fx},${tx}" data-anim-y="${fy},${sy-unitSize*1.45}" data-anim-width="${sw},${fw}" data-anim-height="${sw},${fw}" preserveAspectRatio="xMidYMid meet" pointer-events="none"/>`;
  }
 }
 // Eliminated units remain visibly parked in the painted respawn zone until round cleanup.
 // Six team columns and five unit-number rows allow all 30 units to fit.
 const respawnTeamOrder=['red','yellow','orange','green','white','blue'];
 const respawnRows=[
  [120,135,150,165,180,195],
  [120,145,170,195,220,240],
  [120,150,180,210,240,265],
  [120,150,180,210,240,275],
  [120,150,180,210,240,300]
 ],respawnY=[1880,1890,1900,1910,1920],respawnSize=unitSize;
 for(const p of s.players){
  const team=String(p.color).toLowerCase(),teamKey=({yellow:'tan',orange:'brown'}[team]||team),col=respawnTeamOrder.indexOf(team);
  if(col<0)continue;
  for(const num of (p.respawn_zone||[])){
   if(num<1||num>5)continue;
   const cx=respawnRows[num-1][col],cy=respawnY[num-1],url=`/assets/unit_chits/${teamKey}_${num}.webp`;
   out+=`<image class="respawn-unit-chit" href="${url}" x="${cx-respawnSize/2}" y="${cy-respawnSize/2}" width="${respawnSize}" height="${respawnSize}" preserveAspectRatio="xMidYMid meet" pointer-events="none"><title>${esc(p.name)} · Unit ${num} · Respawn zone</title></image>`;
  }
 }
 if(vis && vis.kind==='grenade' && vis.stage==='result' && vis.to){let [q,r]=vis.to,x=X(Xq(q,r)),y=Y(Yr(q,r)),icon=vis.hit?'/assets/ui/track_kills.webp':(vis.blocked?'/assets/dice/barrel2.png':'/assets/dice/miss.png'),sz=unitSize*.62;out+=`<image class="result-symbol" href="${icon}" x="${x-sz/2}" y="${y-unitSize*.98}" width="${sz}" height="${sz}" preserveAspectRatio="xMidYMid meet" pointer-events="none"/>`;}
 if(vis && vis.kind==='grenade' && ['trails','mark_targets','target','die','result'].includes(vis.stage) && vis.at && Array.isArray(vis.targets)){const [gq,gr]=vis.at,gx=X(Xq(gq,gr)),gy=Y(Yr(gq,gr));for(const t of vis.targets){const [tq,tr]=t.pos,tx=X(Xq(tq,tr)),ty=Y(Yr(tq,tr));{const cols=['#22d3c5','#ff8a35','#e34ccf'];cols.forEach((color,i)=>{const pp=particlePath(gx,gy,tx,ty,i,`${vis.player}:${vis.unit}:${t.key}`),ux=(tx-gx)/(Math.hypot(tx-gx,ty-gy)||1),uy=(ty-gy)/(Math.hypot(tx-gx,ty-gy)||1),offset=(i-1)*scale*.18,sx0=gx+ux*offset,sy0=gy+uy*offset;out+=`<circle class="shot-particle grenade-particle" cx="${sx0}" cy="${sy0}" r="${Math.max(12,scale*.12)}" fill="${color}" style="fill:${color}!important" data-js-anim="1" data-anim-duration="420" data-anim-delay="${i*60}" data-anim-repeat="1" data-anim-keytimes="0,0.55,1" data-anim-cx="${sx0},${pp.mx},${pp.ex}" data-anim-cy="${sy0},${pp.my},${pp.ey}"/>`;});}}}

 if(vis && vis.kind==='grenade' && vis.stage==='flight' && vis.from && vis.to){const [fq,fr]=vis.from,[tq,tr]=vis.to,fx=X(Xq(fq,fr)),fy=Y(Yr(fq,fr)),tx=X(Xq(tq,tr)),ty=Y(Yr(tq,tr)),gs=unitSize;out+=`<image class="grenade-token" href="/assets/grenade_token.png" x="${fx-gs/2}" y="${fy-gs/2}" width="${gs}" height="${gs}" data-js-anim="1" data-anim-duration="2000" data-anim-x="${fx-gs/2},${tx-gs/2}" data-anim-y="${fy-gs/2},${ty-gs/2}" preserveAspectRatio="xMidYMid meet" pointer-events="none"/>`;}else if(vis && vis.kind==='grenade' && ['land','trails','mark_targets','target','die','result'].includes(vis.stage) && (vis.at||vis.to)){const [gq,gr]=vis.at||vis.to,gx=X(Xq(gq,gr)),gy=Y(Yr(gq,gr)),gs=unitSize;out+=`<image class="grenade-token" href="/assets/grenade_token.png" x="${gx-gs/2}" y="${gy-gs/2}" width="${gs}" height="${gs}" preserveAspectRatio="xMidYMid meet" pointer-events="none"/>`; }
 // Pending grenade target preview: show the grenade tile on the chosen landing hex before throw.
 if(s.prompt && s.prompt.kind==='grenade' && window.grenadePreview){
  const [gq,gr]=window.grenadePreview,gx=X(Xq(gq,gr)),gy=Y(Yr(gq,gr));
  const grenadeSize=unitSize;out+=`<image class="grenade-token" href="/assets/grenade_token.png" x="${gx-grenadeSize/2}" y="${gy-grenadeSize/2}" width="${grenadeSize}" height="${grenadeSize}" preserveAspectRatio="xMidYMid meet" pointer-events="none"/>`;
 }
 // Temporary action graphics.

 if(vis && vis.kind==='shot' && ['aim','die','result'].includes(vis.stage) && vis.from && vis.to && vis.from.length===2 && vis.to.length===2){let a=vis.from,b=vis.to,ax=X(Xq(a[0],a[1])),ay=Y(Yr(a[0],a[1])),bx=X(Xq(b[0],b[1])),by=Y(Yr(b[0],b[1]));out+=`<line class="actionline shot-action-line" x1="${ax}" y1="${ay}" x2="${bx}" y2="${by}" stroke="${actionLineColor}" style="stroke:${actionLineColor}!important" marker-end="url(#shotArrow)"/>`;if(vis.stage==='die'){const particleColors=[actionLineColor,actionLineColor,actionLineColor];particleColors.forEach((color,i)=>{const pp=particlePath(ax,ay,bx,by,i,vis.target_key||vis.target||`${vis.player}:${vis.unit}`),ux=(bx-ax)/(Math.hypot(bx-ax,by-ay)||1),uy=(by-ay)/(Math.hypot(bx-ax,by-ay)||1),offset=(i-1)*scale*.18,sx0=ax+ux*offset,sy0=ay+uy*offset;out+=`<circle class="shot-particle" cx="${sx0}" cy="${sy0}" r="${Math.max(12,scale*.12)}" fill="${color}" style="fill:${color}!important" data-js-anim="1" data-anim-duration="420" data-anim-delay="${i*60}" data-anim-repeat="1" data-anim-keytimes="0,0.55,1" data-anim-cx="${sx0},${pp.mx},${pp.ex}" data-anim-cy="${sy0},${pp.my},${pp.ey}"/>`;});}if(vis.stage==='result'&&vis.to){const icon=vis.hit?'/assets/ui/track_kills.webp':(vis.blocked?'/assets/dice/barrel2.png':'/assets/dice/miss.png'),sz=unitSize*.62;out+=`<image class="result-symbol" href="${icon}" x="${bx-sz/2}" y="${by-unitSize*.98}" width="${sz}" height="${sz}" preserveAspectRatio="xMidYMid meet" pointer-events="none"/>`;}}
 
 
 



 // Live player-position markers for the four printed tracks.
 // Board 1 and Board 2 share the same track artwork and therefore use one map.
 const trackMap={
  energy:{y:66,x0:120,step:56,max:32},
  kill:{y:136,x0:120,step:56,max:32},
  respawn:{y:206,x0:120,step:56,max:32},
  ability:{y:276,x0:120,step:56,max:5}
 };
 const trackDefs=[
  ['energy','energy','ENERGY'],
  ['kill','kill_track','KILL'],
  ['respawn','respawn_track','RESPAWN'],
  ['ability','ability_track','ABILITY']
 ];
 for(const [track,field,label] of trackDefs){
  const cfg=trackMap[track],validPlayers=s.players.filter(p=>Number.isFinite(Number(p[field])));
  const groups={};
  for(const p of validPlayers){
   const value=Math.max(0,Math.min(cfg.max,Math.round(Number(p[field]))));
   (groups[value]||(groups[value]=[])).push(p);
  }
  for(const [valueText,owners] of Object.entries(groups)){
   const value=Number(valueText),cx=cfg.x0+cfg.step*value;
   owners.forEach((p,i)=>{
    const offset=(i-(owners.length-1)/2)*8,cxMarker=cx+offset,cy=cfg.y;
    const logoKey=({yellow:'tan',orange:'brown'}[String(p.color).toLowerCase()]||String(p.color).toLowerCase());
    const logoUrl=teamLogoPath(p.color);
    out+=`<g class="track-player-marker" pointer-events="none"><title>${esc(p.name)} · ${esc(teamDisplayName(p.color))} · ${label} ${value}</title><image href="${logoUrl}" x="${cxMarker-27}" y="${cy-27}" width="54" height="54" preserveAspectRatio="xMidYMid meet"/></g>`;
   });
  }
 }
 // White halo identifies the current turn-track node. Printed point values in the artwork are untouched.
 const turnNodes=[[1381,352],[1623,352],[1861,352],[1861,603],[1861,787],[1861,987],[1861,1199],[1861,1399]];
 const turnIndex=Math.max(0,Math.min(7,Number(s.round_index)||0));
 const [turnX,turnY]=turnNodes[turnIndex];
 out+=`<rect x="${turnX-43}" y="${turnY-43}" width="86" height="86" rx="8" fill="none" stroke="#fff" stroke-width="8" pointer-events="none"/><rect class="current-turn-highlight" x="${turnX-39}" y="${turnY-39}" width="78" height="78" rx="6" fill="none" stroke="${boardAccent}" stroke-width="3" pointer-events="none"/>`;
 const renderKey=JSON.stringify({phase:s.phase,round:s.round_index,players:s.players.map(p=>[p.name,p.units.map(u=>[u.number,(s.visual&&s.visual.kind==='move'&&s.visual.player===p.name&&Number(s.visual.unit)===Number(u.number)&&Array.isArray(s.visual.path)&&s.visual.path.length?s.visual.path[0]:u.position),u.ability]),p.respawn_zone]),board:s.board,visual:s.visual,prompt:s.prompt});
 if(svg.dataset.renderKey!==renderKey){svg.innerHTML=out;svg.dataset.renderKey=renderKey;startMovementAnimation(svg);startBoardAnimations(svg);}
}
let movementRafId=0,movementAnimationKey='';
function startMovementAnimation(svg){
 if(movementRafId)cancelAnimationFrame(movementRafId);
 movementRafId=0;movementAnimationKey='';
 const group=svg?.querySelector('.unit-motion[data-motion-points]');
 if(!group)return;
 const raw=group.getAttribute('data-motion-points')||'';
 const points=raw.split(';').map(part=>part.split(',').map(Number)).filter(pt=>pt.length===2&&pt.every(Number.isFinite));
 if(points.length<2)return;
 const key=raw;movementAnimationKey=key;
 const lengths=[0];
 for(let i=1;i<points.length;i++)lengths.push(lengths[i-1]+Math.hypot(points[i][0]-points[i-1][0],points[i][1]-points[i-1][1]));
 const total=lengths[lengths.length-1]||1,duration=2000,start=performance.now();
 group.setAttribute('transform','translate(0 0)');
 function frame(now){
  if(movementAnimationKey!==key||!group.isConnected)return;
  const progress=Math.max(0,Math.min(1,(now-start)/duration)),distance=progress*total;
  let segment=1;
  while(segment<lengths.length-1&&lengths[segment]<distance)segment++;
  const before=lengths[segment-1],span=lengths[segment]-before||1,t=Math.max(0,Math.min(1,(distance-before)/span));
  const x=points[segment-1][0]+(points[segment][0]-points[segment-1][0])*t-points[0][0];
  const y=points[segment-1][1]+(points[segment][1]-points[segment-1][1])*t-points[0][1];
  group.setAttribute('transform',`translate(${x.toFixed(2)} ${y.toFixed(2)})`);
  if(progress<1)movementRafId=requestAnimationFrame(frame);
  else{movementRafId=0;group.setAttribute('transform',`translate(${(points[points.length-1][0]-points[0][0]).toFixed(2)} ${(points[points.length-1][1]-points[0][1]).toFixed(2)})`);}
 }
 movementRafId=requestAnimationFrame(frame);
}
let boardAnimationFrames=[];
function startBoardAnimations(svg){
 for(const id of boardAnimationFrames)cancelAnimationFrame(id);
 boardAnimationFrames=[];
 if(!svg)return;
 const animated=svg.querySelectorAll('[data-js-anim="1"]');
 animated.forEach(el=>{
  const attrs=['x','y','width','height','cx','cy'].filter(name=>el.hasAttribute('data-anim-'+name));
  if(!attrs.length)return;
  const values={};
  for(const name of attrs){
   const nums=(el.getAttribute('data-anim-'+name)||'').split(',').map(Number);
   if(nums.length<2||nums.some(n=>!Number.isFinite(n)))return;
   values[name]=nums;
   el.setAttribute(name,String(nums[0]));
  }
  const duration=Math.max(1,Number(el.getAttribute('data-anim-duration'))||1000);
  const delay=Math.max(0,Number(el.getAttribute('data-anim-delay'))||0);
  const repeat=el.getAttribute('data-anim-repeat')==='1';
  const keyTimes=(el.getAttribute('data-anim-keytimes')||'').split(',').map(Number);
  const start=performance.now();
  function frame(now){
   if(!el.isConnected)return;
   const elapsed=now-start-delay;
   if(elapsed<0){boardAnimationFrames.push(requestAnimationFrame(frame));return;}
   let progress=elapsed/duration;
   if(repeat)progress=progress%1;
   else progress=Math.min(1,progress);
   for(const name of attrs){
    const points=values[name];
    let idx,t;
    if(keyTimes.length===points.length&&keyTimes.every(Number.isFinite)){
     idx=0;while(idx<keyTimes.length-2&&progress>keyTimes[idx+1])idx++;
     const span=keyTimes[idx+1]-keyTimes[idx]||1;t=Math.max(0,Math.min(1,(progress-keyTimes[idx])/span));
    }else{const scaled=progress*(points.length-1);idx=Math.min(points.length-2,Math.floor(scaled));t=progress>=1&&!repeat?1:scaled-idx;}
    const value=progress>=1&&!repeat?points[points.length-1]:points[idx]+(points[idx+1]-points[idx])*t;
    el.setAttribute(name,String(value));
   }
   if(repeat||elapsed<duration)boardAnimationFrames.push(requestAnimationFrame(frame));
  }
  boardAnimationFrames.push(requestAnimationFrame(frame));
 });
}
function updateMovementDiagnostics(s){
 const box=$('movementdebug');if(!box)return;
 const v=s&&s.visual;
 if(!v||v.kind!=='move'){box.classList.remove('active');return;}
 box.classList.add('active');
 const svg=$('board');
 const movingGroup=svg?.querySelector('.unit-motion[data-motion-points]');
 const matches=(s.players||[]).flatMap(p=>(p.units||[]).map(u=>({p,u}))).filter(x=>x.p.name===v.player&&Number(x.u.number)===Number(v.unit));
 let transform='unavailable',bbox='unavailable',animInfo='no active JavaScript movement group';
 if(movingGroup){const g=movingGroup;try{const m=g.getCTM();transform=m?`matrix(${[m.a,m.b,m.c,m.d,m.e,m.f].map(n=>Number(n).toFixed(1)).join(', ')})`:'null';}catch(e){transform='error: '+String(e)}try{const b=g.getBBox();bbox=`${b.x.toFixed(1)},${b.y.toFixed(1)} ${b.width.toFixed(1)}x${b.height.toFixed(1)}`;}catch(e){bbox='error: '+String(e)}animInfo=`requestAnimationFrame; points=${g.getAttribute('data-motion-points')}; transform=${g.getAttribute('transform')||'(initial)'}`;}
 const path=Array.isArray(v.path)?v.path.map(p=>p.join(',')).join(' → '):'missing';
 const unit=matches.length?JSON.stringify(matches.map(x=>({position:x.u.position,alive:x.u.alive}))):'NO MATCHING UNIT';
 const info=`PAINT ARENA MOVEMENT DIAGNOSTICS\nvisual: ${JSON.stringify({kind:v.kind,player:v.player,unit:v.unit,action_card:v.action_card})}\npath: ${path}\nmatching unit state: ${unit}\nJavaScript movement: ${animInfo}\nunit group CTM: ${transform}\nunit group bbox: ${bbox}\nboard renderKey: ${svg?.dataset?.renderKey?'present':'missing'}\nIf this panel never appears during a move, the browser is not receiving visual.kind="move".`;
 box.textContent=info;
}
function renderExecutionDice(s){
 const host=$('executiondice');if(!host)return;
 const v=s&&s.visual;
 if(!v||!['shot','grenade'].includes(v.kind)||!['die','result'].includes(v.stage)||!Array.isArray(v.dice_results)){host.innerHTML='';return;}
 host.innerHTML=v.dice_results.map((face,i)=>{const src=face==='NO'?'/assets/dice/miss.png':face==='BLOCKED'?'/assets/dice/barrel2.png':'/assets/dice/blank.png';return `<img src="${src}" alt="Die ${i+1}: ${esc(face)}">`;}).join('');
}
async function changeTeamControl(color,control){if(!confirm(control==='ai'?'Take over this offline team with AI?':'Return this team to human control?'))return;try{const r=await fetch(apiPath('/api/control'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({color,control})});const j=await r.json();if(!r.ok)throw Error(j.error||'Could not change team control.');poll();}catch(e){alert(e.message||String(e));}}
function renderPlayers(s){
 let players=(s.players||[]).slice();
 if(Array.isArray(s.execution_order)&&s.execution_order.length){const rank=new Map(s.execution_order.map((name,i)=>[name,i]));players.sort((a,b)=>(rank.get(a.name)??999)-(rank.get(b.name)??999));}
 const icon=(file)=>`<img src="/assets/ui/${file}.webp" alt="">`;
 $('players').innerHTML=players.map(p=>`<div class="player ${p.name==='You'?'you':''} ${p.name===s.execution_current?'active-turn':''}" style="--team:${colors[p.color]}"><div class="player-teamhead"><img src="/assets/team_banners/${logoName[p.color]||p.color}.webp" alt="${teamLabel[p.color]} team banner"></div><div class="stats"><b>${p.name===s.first_bidder?'<img class="first-player-marker" src="/assets/startplayer.webp" alt="First bidder">':''}${esc(p.display_name||p.profile||'Human')}</b>${p.human?`<span class="connection-status ${p.connected?'online':'offline'}"><i></i>${p.connected?'Online':'Offline'}</span>`:''}${s.is_host&&p.human&&!p.connected?`<button class="small" onclick="changeTeamControl('${p.color}','ai')">Take over</button>`:''}${s.is_host&&p.control_changeable&&!p.human?`<button class="small" onclick="changeTeamControl('${p.color}','human')">Return to human</button>`:''}<div class="metric-row"><strong class="vp-score">${icon('points')} ${p.points} VP</strong><span class="metric">${icon('track_energy')} ${p.energy}</span><span class="metric">${icon('track_kills')} ${p.kill_track}</span><span class="metric">${icon('track_respawn')} ${p.respawn_track}</span><span class="metric">${icon('track_abilities')} ${p.ability_track}</span></div></div></div>`).join('');
}

async function answer(data){let r=await fetch(apiPath('/api/answer'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});let j=await r.json();if(!r.ok)alert(j.message||j.error||'Could not submit choice');poll();}
function field(label,html){return `<div class="field"><label>${label}</label>${html}</div>`}
function summaryTeamRow(x,gameEnd,winner=false){
 const logo=logoName[x.color]||x.color||'blue',name=teamLabel[x.color]||x.color||'Team',b=x.breakdown||{};
 const metric=(file,value,label)=>Number(value||0)!==0?`<span class="summary-metric"><img src="/assets/ui/${file}.webp" alt="${label}"> ${value}</span>`:'';
 const detail=[metric('score_red',b.red,'Red scoring'),metric('score_green',b.green,'Green scoring'),metric('score_blue',b.blue,'Blue scoring'),metric('track_energy',b.energy,'Energy track'),metric('track_kills',b.kill,'Kill track'),metric('track_respawn',b.respawn,'Respawn track'),metric('track_abilities',b.ability,'Ability track')].join('');
 return `<div class="summary-team"><div class="summary-team-head"><img src="/assets/team_banners/${logo}.webp" alt="${name} team banner">${winner?'<b>🏆</b>':''}<span>${gameEnd?x.points:(x.round_points>=0?'+':'')+x.round_points} VP</span></div><div class="summary-detail">${detail}</div></div>`;
}
function renderPrompt(p){let signature=p?JSON.stringify(p):'__no_prompt__';if(signature===renderedPromptSignature)return;renderedPromptSignature=signature;let box=$('promptbody');$('prompttitle').textContent=p?p.title:'Waiting for game';const cardPanel=$('executioncardpanel');if(p&&(p.kind==='round_summary'||p.kind==='game_summary')){box.parentElement.style.display='none';cardPanel.style.display='none';const isRound=p.kind==='round_summary',summaryHost=$('summarycontent');summaryHost.style.display='block'; summaryHost.classList.toggle('summary-side-content',isRound);summaryHost.innerHTML=`<h2>${isRound?`Round ${Number(p.data.round||0)+1} summary`:'Game summary'}</h2><div class="summary-inline">${isRound?[...p.data.standings].sort((a,b)=>(b.round_points||0)-(a.round_points||0)).map(x=>summaryTeamRow(x,false)).join(''):`${[...p.data.standings].sort((a,b)=>b.points-a.points).map((x,i)=>summaryTeamRow(x,true,i===0)).join('')}<div class="muted">${esc(displayTeamText(p.data.result))}</div>`}<button class="primary" onclick="answer({yes:true})">OK</button></div>`;return;}else{$('summarycontent').style.display='none'; $('summarycontent').classList.remove('summary-side-content');$('executioncardcontent').style.display=state?.phase==='EXECUTION'?'block':'none';box.parentElement.style.display='';if(cardPanel&&!['BIDDING','PLANNING','EXECUTION'].includes(state?.phase))cardPanel.style.display='none';}if(!p){box.innerHTML='<span class="muted">Game is processing…</span>';return;}let d=p.data||{};let html='';
 if(p.kind==='bid'){html=`<div class="muted">Energy available: ${d.energy}</div>`;}else if(p.kind==='plan_wait'){html=`<div class="muted">${esc(d.message||'Waiting for the other human players to finish planning.')}</div>`;}else if(p.kind==='plan'){html=`<div class="plan-intro"><b>Build your action plan</b><span>Click a unit square to choose a unit. Click the card area above or below it to choose an action card. Fill ${d.action_count} slots, then lock in your plan on the planning board.</span></div><div id="planstatus" class="plan-status">Select a unit and card for each active slot.</div>`;}
 else if(p.kind==='respawn'){html=`<div class="muted">Click one of the bright cyan highlighted starting spaces on the board to place Unit ${d.unit}. Occupied spaces are unavailable. You can also use a button below.</div><div class="unitlist">${d.spaces.map((pos,i)=>`<div class="choice"><span>Starting space ${i+1} · (${pos[0]}, ${pos[1]})</span><button class="primary" onclick="answer({position:[${pos[0]},${pos[1]}]})">Respawn here</button></div>`).join('')}</div>`;}
 else if(p.kind==='move'){let maxLen=Math.max(0,...d.paths.map(x=>x.length));let legalPaths=d.paths.filter(path=>path.length===maxLen);html=`<div class="muted">${esc(d.card)} · Unit ${d.unit} · ${legalPaths.length} legal maximum-distance path${legalPaths.length===1?'':'s'}</div><div class="muted">Choose a highlighted destination directly on the board.</div>`;}
 else if(p.kind==='shot'){html=`<div class="muted">Click a highlighted enemy unit on the board, or use the target list. Estimated hit chance is shown.</div><div class="unitlist">${d.targets.map((t,i)=>`<div class="choice"><span>${esc(displayTeamText(t.player))} U${t.unit} (${t.pos.join(',')}) · ${Math.round(t.chance*100)}%${t.cover?' · cover':''}</span><button onclick="answer({choice:${i}})">Target</button></div>`).join('')}</div>`;}
 else if(p.kind==='grenade'){window.grenadePreview=null;html=field('Target hex',`<select id="grenade" onchange="previewGrenade()">${d.positions.map(x=>`<option value="${x.join(',')}">${x.join(',')}</option>`).join('')}</select>`)+`<button class="primary" onclick="submitGrenade()">Throw grenade</button>`;}
 else if(p.kind==='step'){html=`<div class="muted">The board is paused before this action. Review the current positions, then advance one action at a time.</div><div class="choice"><span><b>${esc(displayTeamText(d.player))}</b> · ${esc(d.card)} · Unit ${d.unit}<br>Action ${d.action_number} for this player</span><span class="pill">Next action</span></div><button class="primary" onclick="answer({step:true})">Resolve next action</button>`;}

 else if(p.kind==='continue'){html=`<div>Round ${d.rounds_completed} is complete. Continue to the next round?</div><div class="row"><button class="primary" onclick="answer({yes:true})">Continue</button><button onclick="answer({yes:false})">Stop and save</button></div>`;}
 box.innerHTML=html;}
function chooseMoveAt(q,r){if(!state||!state.prompt||state.prompt.kind!=='move')return;let paths=state.prompt.data.paths;let i=paths.findIndex(p=>p.length&&p[p.length-1][0]===q&&p[p.length-1][1]===r);if(i>=0)answer({choice:i});}
function chooseRespawnAt(q,r){if(!state||!state.prompt||state.prompt.kind!=='respawn')return;const spaces=state.prompt.data.spaces||[];if(spaces.some(p=>Number(p[0])===q&&Number(p[1])===r))answer({position:[q,r]});}
function chooseShotAt(owner,num){if(!state||!state.prompt||state.prompt.kind!=='shot')return;let i=state.prompt.data.targets.findIndex(t=>t.player===owner&&t.unit===num);if(i>=0)answer({choice:i});}
function chooseGrenadeAt(q,r){if(!state||!state.prompt||state.prompt.kind!=='grenade')return;let positions=state.prompt.data.positions;let i=positions.findIndex(p=>p[0]===q&&p[1]===r);if(i>=0)answer({position:[q,r]});}
function placeGraphicalBid(slot,bid){if(!state||!state.prompt||state.prompt.kind!=='bid')return;let s=state.prompt.data.slots.find(x=>x.number===slot);if(!s||!s.legal_bids.includes(bid))return;answer({slot,bid});}
function submitBid(){answer({slot:Number($('slot').value),bid:Number($('bid').value)});}
 function bidBoardLayout(key){
  const layouts={
   board1_front:[1100,1770,2450],
   board1_back:[1760,2460],
   board2_front:[430,1170,1880],
   board2_back:[520]
  };
  return layouts[key]||[];
 }
 function teamLogoKey(color){return ({yellow:'tan',orange:'brown'}[String(color||'').toLowerCase()]||String(color||'').toLowerCase());}
 function teamLogoPath(color){const key=teamLogoKey(color),ext=['blue','red','tan','white'].includes(key)?'webp':'png';return `/assets/team_logos/${key}.${ext}`;}
 let planBoardLastPhase='';
 let bidBoardLastPhase='';
 function togglePlanBoard(force){const content=$('planboardcontent'),button=$('planboardtoggle');if(!content||!button)return;const open=force===undefined?content.classList.contains('hidden'):!!force;content.classList.toggle('hidden',!open);button.textContent=open?'Hide':'Show';button.setAttribute('aria-expanded',String(open));}
 function toggleBidBoard(force){const content=$('bidboardcontent'),button=$('bidboardtoggle');if(!content||!button)return;const open=force===undefined?content.classList.contains('hidden'):!!force;content.classList.toggle('hidden',!open);button.textContent=open?'Hide':'Show';button.setAttribute('aria-expanded',String(open));}
 function renderBidBoard(s){
  const host=$('bidboardview');if(!host)return;
  const slots=(s.bid_slots||[]).slice().sort((a,b)=>a.number-b.number);
  if(!slots.length){host.innerHTML='<div class="muted" style="padding:18px;text-align:center">Bidding results will appear here after the bidding phase.</div>';return;}
  const count=s.players.length;
  const selection={2:[['board1_back',2]],3:[['board1_back',2],['board2_back',1]],4:[['board1_front',3],['board2_back',1]],5:[['board1_back',2],['board2_front',3]],6:[['board1_front',3],['board2_front',3]]}[count]||[];
  const prompt=s.prompt&&s.prompt.kind==='bid'?s.prompt.data:null;
  const promptSlots=new Map((prompt?.slots||[]).map(x=>[Number(x.number),x]));
  const bidPanel=host.closest('#bidboardpanel');if(bidPanel)bidPanel.classList.toggle('single-layout',selection.length===1);
  const currentBidder=s.current_bidder||prompt?.player;let html=`<div class="bid-banner-row">${(s.bid_order||[]).map(p=>`<img class="bid-banner ${p.name===currentBidder?'bidding-now':''}" src="/assets/team_banners/${teamLogoKey(p.color)}.webp" alt="${esc(p.display_name||p.name)} team banner">`).join('')}</div><div class="bidboards-row ${selection.length===1?'single-layout':''}">`;
  let nextSlot=1;
  for(const [boardKey,slotCount] of selection){
   const boardNum=boardKey.startsWith('board1')?1:2;
   const slotCenters=bidBoardLayout(boardKey);
   const bidOffset=boardKey.startsWith('board1_')?{x:70,y:-35}:boardKey==='board2_front'?{x:0,y:-140/3}:{x:-70,y:-35};
   // Fine alignment offsets are incremental from the original artwork centers.
   // One bid-cell box is about 140 board units wide/high.
   const slotAdjust={board1_front:[{x:-37,y:0},{x:0,y:0},{x:0,y:0}],board2_back:[{x:0,y:0}],board1_back:[{x:0,y:0},{x:0,y:4}],board2_front:[{x:0,y:4},{x:0,y:4},{x:0,y:4}]}[boardKey]||[];
   const asset=`/assets/bidboards/${boardKey}.webp`;
   html+=`<div class="bid-board ${selection.length===1?'single':''}"><div class="bid-board-canvas"><img class="board-art" src="${asset}" alt="Bid board ${boardNum} ${boardKey.endsWith('back')?'back':'front'}">`;
   for(let j=0;j<slotCount;j++){
    const slotNo=nextSlot++,center=slotCenters[j],slot=slots.find(x=>Number(x.number)===slotNo)||{number:slotNo,owner:'Open',bid:null,card_names:[]};
    const pslot=promptSlots.get(slotNo),legal=new Set(pslot?.legal_bids||[]);
    const owner=slot.owner&&slot.owner!=='Open'?slot.owner:null;
    const ownerPlayer=owner&&s.players.find(p=>p.name===owner);
    const logo=ownerPlayer?teamLogoPath(ownerPlayer.color):null;
    const values=[{v:0,x:center,y:200},...[
      [1,2,3],[5,7,9],[12,15,19],[23,27,32]
    ].flatMap((row,ri)=>row.map((v,ci)=>({v,x:center+(ci-1)*140,y:345+ri*145})))].map((c,ci)=>({...c,x:c.x+bidOffset.x+(slotAdjust[j]?.x||0),y:c.y+bidOffset.y+(slotAdjust[j]?.y||0)}));
    for(const cell of values){
     const selected=owner&&Number(slot.bid)===cell.v;
     const clickable=!!pslot&&legal.has(cell.v);
     const title=clickable?`Bid ${cell.v} on slot ${slotNo}`:owner?`Slot ${slotNo}: ${owner} bid ${slot.bid}`:`Slot ${slotNo} · ${cell.v}`;
     html+=`<button class="bid-cell-hit ${selected?'selected':''}" style="left:${cell.x/2999*100}%;top:${cell.y/1199*100}%" ${clickable?`onclick="placeGraphicalBid(${slotNo},${cell.v})"`:'disabled'} title="${esc(title)}">${selected&&logo?`<img src="${logo}" alt="${esc(owner)}">`:''}</button>`;
    }
    const cards=slot.card_names||slot.cards||[];
    html+=`<div class="bid-card-stack" style="left:${(center+bidOffset.x+(slotAdjust[j]?.x||0))/2999*100}%;top:${78+(bidOffset.y+(slotAdjust[j]?.y||0))/1199*100}%">`;
    if(cards.length){
     cards.forEach((c,i)=>{const slug=String(c).toLowerCase().trim().replace(/[^a-z0-9]+/g,'_').replace(/^_|_$/g,'');html+=`<img src="/assets/cards/bid_${slug}.webp" alt="${esc(String(c))}" style="top:${i*13}px" onerror="this.style.display='none'">`;});
    }else html+=`<span class="empty-slot">Slot ${slotNo}</span>`;
    html+='</div>';
   }
   html+='</div></div>';
  }
  html+='</div>';
  host.innerHTML=html;
 }

let activePlanRow=0;
function planTeamKey(c){return ({yellow:'tan',orange:'brown'}[String(c||'').toLowerCase()]||String(c||'').toLowerCase());}
function planCardSlug(c){return String(c||'').toLowerCase().trim().replace(/[^a-z0-9]+/g,'_').replace(/^_|_$/g,'');}
function renderPlanBoard(s){
 const host=$('planboardview');if(!host)return;
 const planningPrompt=s.prompt&&s.prompt.kind==='plan'?s.prompt:null;
 const executionPlan=(!planningPrompt&&['PLANNING','EXECUTION'].includes(s.phase))?s.plan_display:null;
 if(!planningPrompt&&!executionPlan){host.classList.remove('hidden');host.innerHTML='<div class="muted" style="padding:18px;text-align:center">Your planning board will appear here when planning begins.</div>';return;}
 const d=planningPrompt?(planningPrompt.data||{}):(executionPlan||{}),player=s.players.find(p=>p.name===d.player),team=planTeamKey(player?.color||d.color);
 const readonly=!planningPrompt;
 window.planTeam=team;window.planCardOptions=d.card_options||[];window.planUnits=d.units||[];window.planCount=Number(d.action_count||0);
 const promptKey=`${d.player||''}:${s.round_index}:${planningPrompt?.created||'execution'}`;if(window.planPromptKey!==promptKey){window.planPromptKey=promptKey;window.planAssignments=Array.from({length:8},()=>({card:'',source:'',unit:null}));if(readonly){for(let i=0;i<8;i++){const a=(d.actions||[])[i];if(a)window.planAssignments[i]={card:a.card||'',source:a.source||a.card_source||'hand',unit:Number(a.unit)};}}}
 const xs=[380,1100,1840,2660],ys=[240,955],bottomUp=38;
 // First and last columns are already aligned. Space the two middle
 // columns evenly between those fixed endpoints.
 const slotX=[338,338+(2453-338)/3,338+2*(2453-338)/3,2453];
 // Card hit areas sit immediately outside the board edge: above the top
 // unit row and below the bottom unit row, extending beyond the artwork.
 const tileWidth=2999*.138,tileHeight=1199*.31,cardHeight=1199*.48,slotShift=tileWidth/6;
 const topCardY=(ys[0]-tileHeight/2)-(cardHeight/2)-(cardHeight/3),bottomCardY=(ys[1]-bottomUp+tileHeight/2)+(cardHeight/2)+(cardHeight/3);
 let html=`<div class="planboard-canvas"><img class="plan-art" src="/assets/planning_boards/${team}.webp" alt="${team} planning board">`;
 for(let i=0;i<8;i++){
  const row=i<4?0:1,col=i%4,x=slotX[col]+slotShift,y=ys[row]-(row?bottomUp:0),active=i<window.planCount,a=window.planAssignments[i]||{};
  const unit=window.planUnits.find(u=>Number(u.number)===Number(a.unit));
  const unitSrc=unit?`/assets/tiles/${team}_${unit.number}.webp`:'';
  // NO counters belong to the final three unit positions, not to the
  // ordinal position among all unused actions. Render only if that slot is unused.
  const unusedNoChit=(!active&&i>=5)?`/assets/no_chits/${team}_${i-4}.webp`:'';
  const cardSrc=a.card?(a.source==='bid'?`/assets/cards/bid_${planCardSlug(a.card)}.webp`:`/assets/cards/hand_${team}_${planCardSlug(a.card)}.webp`):'';
  html+=`<button class="plan-slot unit-slot ${active?'':'inactive'} ${unusedNoChit?'no-chit':unit?'':'empty'}" data-label="Unit ${i+1}" style="left:${x/2999*100}%;top:${y/1199*100}%" ${readonly?'disabled':''} onclick="openPlanPicker(${i},'unit')" title="Choose unit for action ${i+1}">${unitSrc?`<img src="${unitSrc}" alt="Unit ${unit.number}">`:unusedNoChit?`<img src="${unusedNoChit}" alt="Unused action slot">`:``}</button>`;
  const cy=row===0?topCardY:bottomCardY;
  html+=`<button class="plan-slot card-slot ${active?'':'inactive'} ${cardSrc?'':'empty'}" data-label="Card ${i+1}" style="left:${x/2999*100}%;top:${cy/1199*100}%" ${readonly?'disabled':''} onclick="openPlanPicker(${i},'card')" title="Choose card for action ${i+1}">${cardSrc?`<img src="${cardSrc}" alt="${esc(a.card)}">`:''}</button>`;
 }
 const filled=window.planAssignments.slice(0,window.planCount).every(a=>a&&a.card&&a.unit!==null&&a.unit!==undefined);
 if(planningPrompt&&filled)html+=`<button class="primary plan-lock-in" onclick="submitPlan()">Lock in plan</button>`;
 html+='</div>';
 host.innerHTML=html;host.classList.remove('hidden');
}
function openPlanPicker(index,kind){
 if(!state||state.prompt?.kind!=='plan'||index>=window.planCount)return;
 window.activePlanIndex=index;window.activePlanKind=kind;
 const dialog=$('planpicker'),grid=$('planpicker-grid');let html='';
 if(kind==='unit'){
  $('planpicker-title').textContent=`Choose a unit · Action ${index+1}`;
  const current=window.planAssignments[index]?.unit;
  html+=`<button class="plan-pick clear-pick" onclick="choosePlanUnit(null)"><span style="font-size:30px;font-weight:900">×</span><small>Blank · remove unit</small></button>`;
  for(const u of window.planUnits){const count=window.planAssignments.filter((a,i)=>i!==index&&Number(a.unit)===Number(u.number)).length;const disabled=count>=2;html+=`<button class="plan-pick" ${disabled?'disabled':''} onclick="choosePlanUnit(${u.number})"><img src="/assets/tiles/${window.planTeam}_${u.number}.webp" alt="Unit ${u.number}"><small>Unit ${u.number}${u.ability?' · '+esc(u.ability):''}${disabled?' · Full':''}</small></button>`;}
 }else{
  $('planpicker-title').textContent=`Choose an action card · Action ${index+1}`;
  const opts=window.planCardOptions||[];
  html+=`<button class="plan-pick clear-pick" onclick="choosePlanCard('', '')"><span style="font-size:30px;font-weight:900">×</span><small>Blank · remove card</small></button>`;
  for(const o of opts){const used=window.planAssignments.filter((a,i)=>i!==index&&a.card===o.card&&a.source===o.source).length;const disabled=used>=Number(o.count||0);const src=o.source==='bid'?`/assets/cards/bid_${planCardSlug(o.card)}.webp`:`/assets/cards/hand_${window.planTeam}_${planCardSlug(o.card)}.webp`;html+=`<button class="plan-pick" ${disabled?'disabled':''} onclick="choosePlanCard('${esc(o.card)}','${esc(o.source)}')"><img src="${src}" alt="${esc(o.label)}" onerror="this.style.opacity='.2'"><small>${esc(o.label)}${disabled?' · Used':''}</small></button>`;}
 }
 grid.innerHTML=html;dialog.classList.remove('hidden');
}
function closePlanPicker(){$('planpicker').classList.add('hidden');}
function choosePlanUnit(n){const i=window.activePlanIndex;if(n!==null&&window.planAssignments.filter((a,j)=>j!==i&&Number(a.unit)===Number(n)).length>=2)return;window.planAssignments[i].unit=n===null?null:Number(n);closePlanPicker();refreshPlanBoard();}
function choosePlanCard(card,source){const i=window.activePlanIndex;if(!card){window.planAssignments[i].card='';window.planAssignments[i].source='';closePlanPicker();refreshPlanBoard();return;}const opt=window.planCardOptions.find(o=>o.card===card&&o.source===source);if(!opt)return;const used=window.planAssignments.filter((a,j)=>j!==i&&a.card===card&&a.source===source).length;if(used>=Number(opt.count||0))return;window.planAssignments[i].card=card;window.planAssignments[i].source=source;closePlanPicker();refreshPlanBoard();}
function refreshPlanBoard(){if(state){renderPlanBoard(state);const complete=window.planAssignments.slice(0,window.planCount).every(a=>a.card&&a.source&&a.unit);$('planstatus').textContent=complete?'All action slots are filled. Review your choices and lock in the plan.':'Choose a unit and a card for each active slot.';}}
function submitPlan(){let actions=[];for(let i=0;i<window.planCount;i++){const a=window.planAssignments[i];if(!a||!a.card||!a.source||!a.unit){$('planstatus').textContent=`Complete both the unit and card for action ${i+1}.`;return;}actions.push({card:a.card,source:a.source,unit:Number(a.unit)});}const counts={};for(const a of actions)counts[a.unit]=(counts[a.unit]||0)+1;if(Object.values(counts).some(n=>n>2)){$('planstatus').textContent='A unit may receive at most two actions.';return;}answer({actions});}
function previewGrenade(){let [q,r]=$('grenade').value.split(',').map(Number);window.grenadePreview=[q,r];if(state)renderBoard(state);}
function submitGrenade(){let [q,r]=$('grenade').value.split(',').map(Number);answer({position:[q,r]});}
let lastRenderedPhase=null;
function render(s){const previousPhase=lastRenderedPhase;lastRenderedPhase=s.phase;
 const cardPanel=$('executioncardpanel');const summaryPrompt=s.prompt&&(s.prompt.kind==='round_summary'||s.prompt.kind==='game_summary');if(cardPanel&&!summaryPrompt){const hasExecutionCard=s.phase==='EXECUTION'&&s.execution_card?.card_image&&s.execution_card?.unit_tile_image;cardPanel.style.display=hasExecutionCard?'block':'none';$('executioncardcontent').style.display=hasExecutionCard?'block':'none';if(hasExecutionCard){if($('executioncardtitle'))$('executioncardtitle').textContent='';$('executioncardimage').src=s.execution_card.card_image;$('executionunittile').src=s.execution_card.unit_tile_image;}}state=s;if($('phase'))$('phase').textContent=s.phase+(s.stage?' · '+s.stage:'');if($('newgame'))$('newgame').disabled=false;const phaseLabel=(s.prompt&&(s.prompt.kind==='round_summary'||s.prompt.kind==='game_summary'))?'Scoring':({BIDDING:'Bidding',PLANNING:'Planning',EXECUTION:'Execution',SCORING:'Scoring'}[s.phase]||'');const phaseRound=Math.min(8,Number((s.prompt&&(s.prompt.kind==='round_summary'||s.prompt.kind==='game_summary'))?((s.prompt.data||{}).round??s.round_index??0):(s.round_index||0))+1);const turnLine=s.phase==='EXECUTION'&&s.execution_turn?`<div>Turn ${s.execution_turn}</div>`:'';$('phaseinfo').innerHTML=phaseLabel?`<div>Round ${phaseRound}</div><div>${phaseLabel}</div>${turnLine}`:'';$('executionsidepanel').style.display=phaseLabel?'flex':'none';const bidding=s.phase==='BIDDING',showPlan=s.phase==='PLANNING'||s.phase==='EXECUTION';$('board').style.display='block';$('bidboardpanel').style.display='block';$('planboardpanel').style.display='block';if(bidBoardLastPhase!==s.phase){toggleBidBoard(bidding);bidBoardLastPhase=s.phase;}if(showPlan&&planBoardLastPhase!==s.phase)togglePlanBoard(true);else if(!showPlan&&planBoardLastPhase!==s.phase)togglePlanBoard(false);planBoardLastPhase=s.phase;renderBidBoard(s);renderPlanBoard(s);const boardRenderSignature=JSON.stringify({phase:s.phase,board:s.board,players:(s.players||[]).map(p=>({name:p.name,color:p.color,units:(p.units||[]).map(u=>({number:u.number,position:(s.visual&&s.visual.kind==='move'&&s.visual.player===p.name&&Number(s.visual.unit)===Number(u.number)&&Array.isArray(s.visual.path)&&s.visual.path.length?s.visual.path[0]:u.position),alive:u.alive,ability:u.ability})),respawn_zone:p.respawn_zone})),prompt:s.prompt,visual:s.visual,grenadePreview:window.grenadePreview});if(boardRenderSignature!==lastBoardRenderSignature){lastBoardRenderSignature=boardRenderSignature;renderBoard(s);}renderExecutionDice(s);renderPlayers(s);renderPrompt(s.prompt);if(previousPhase!=='BIDDING'&&s.phase==='BIDDING'){setTimeout(()=>{$('bidboardview')?.scrollIntoView({behavior:'smooth',block:'start'});},80);}if(s.error){$('prompttitle').textContent='Game startup/runtime error';$('promptbody').innerHTML='<pre style="white-space:pre-wrap;color:#ff9b9b">'+esc(s.error)+'</pre>';}$('events').innerHTML=s.events.slice(-16).reverse().map(e=>`<div><b>${esc(e.phase)}</b> · ${esc(displayTeamText(e.player||'Game'))}: ${esc(displayTeamText(e.detail))}</div>`).join('');const pm=s.planning_metrics||[];$('planningperf').innerHTML=pm.length?pm.slice(-8).reverse().map(m=>{const d=m.details||{};const detail=Object.keys(d).length?`<div class="muted">${Object.entries(d).map(([k,v])=>`${esc(k.replaceAll('_',' '))}: ${typeof v==='number'?(Number.isInteger(v)?String(v):v.toFixed(3)):esc((typeof v==='object'&&v!==null)?JSON.stringify(v):v)}`).join(' · ')}</div>`:'';return `<div><b>Round ${m.round}</b> · ${esc(displayTeamText(m.player))} · ${esc(m.planner)}: <b>${Number(m.seconds).toFixed(2)}s</b>${detail}</div>`}).join(''):'<span class="muted">AI planning times will appear here after the first round.</span>'; }
async function newGame(){let r=await fetch(apiPath('/api/reset'),{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});let j=await r.json();if(!r.ok){alert(j.error||'Cannot reset yet.');return;}clearGameSession();state=null;$('gameui').classList.add('hidden');$('setup').classList.remove('hidden');$('newgame').style.display='none';$('seed').value=String(Math.floor(Math.random()*900000000)+100000000);$('setupmsg').textContent='';$('phase').textContent='Setup';$('newgame').disabled=true;poll();}
 async function poll(){if(pollInFlight||!activeGameId)return;pollInFlight=true;try{let r=await fetch(apiPath('/api/state'),{cache:'no-store'});if(!r.ok)throw Error('State request failed: HTTP '+r.status);let data=await r.json();if(activeGameId&&data.board_name)$('boardsetup').value=data.board_name;if(data.room_code){$('roomcodebadge').textContent='ROOM '+data.room_code;$('roomcodebadge').style.display='inline-flex';}else{$('roomcodebadge').style.display='none';}if(activeGameId&&data.players?.length){$('setup').classList.add('hidden');$('gameui').classList.remove('hidden');$('joingame').style.display='none';$('newgame').style.display=data.is_host?'':'none';}else{$('joingame').style.display='';}try{render(data);}catch(e){console.error('Paint Arena UI render error:',e);$('phase').textContent='UI render error';$('prompttitle').textContent='Browser display error';$('promptbody').innerHTML='<pre style="white-space:pre-wrap;color:#ff9b9b">'+esc(String(e&&e.stack||e))+'</pre>';}}catch(e){console.error('Paint Arena polling error:',e);$('phase').textContent='Server disconnected';$('prompttitle').textContent='Connection error';const msg=String(e&&e.message||e);$('promptbody').textContent=msg;if(activeGameId&&/HTTP (403|404)/.test(msg)){clearGameSession();$('promptbody').textContent='This saved game session is no longer available. The server may have restarted or the game may have expired. You can join a new game with a room code.';}}finally{pollInFlight=false;}}
restoreGameSession();
setInterval(poll,250);poll();
</script></body></html>'''

class GameCancelled(Exception):
 pass

class Bridge:
 def __init__(self):
  self.cv=threading.Condition(); self.control_update=None; self.prompt=None; self.answer=None; self.plan_requests={}; self.plan_answers={}; self.game=None; self.room_code=None; self.seat_tokens={}; self.seat_last_seen={}; self.host_token=None; self.error=None; self.finished=False; self.seed=20261204; self.log_path=None; self.config=None; self.started=False; self.auto_execute=True; self.visual=None; self.execution_card=None; self.stage='IDLE'; self.worker_active=False; self.generation=0; self.planning_positions=None; self.plan_display=None; self.plan_displays={}; self.current_action_player=None; self.current_bidder=None; self.planning_metrics=[]; self.planning_round_started=None; self.game_started_at=None; self.game_started_perf=None; self.phase_timings=[]; self.decision_timings=[]; self.card_plays=[]; self.control_history=[]; self.initial_player_controls={}; self.batch_mode=False
 def ask(self,kind,title,data):
  with self.cv:
   generation=getattr(threading.current_thread(),'game_generation',self.generation)
   if generation!=self.generation: raise GameCancelled('Game cancelled: a new game was started.')
   if self.batch_mode:
    ans={'yes':True};self.decision_timings.append({'round':getattr(self.game,'round_index',0),'phase':getattr(self.game,'phase','UNKNOWN'),'player':None,'decision':kind,'seconds':0.0,'controller_at_prompt':'ai','taken_over':False});return ans
   owner=data.get('player')
   color=data.get('color')
   if not owner and kind in ('move','shot','respawn'):
    owner=next((p.name for p in getattr(self.game,'players',[]) if title.startswith(('Choose movement for '+p.name,'Choose a target for '+p.name,'Choose a starting space for '+p.name))),None)
   if not owner and kind=='grenade' and self.current_action_player: owner=self.current_action_player
   if not owner and color: owner=next((p.name for p in getattr(self.game,'players',[]) if p.color==color),None)
   controller_at_prompt=self._controller_for(owner); self.prompt={'kind':kind,'title':title,'data':data,'created':time.time(),'owner':owner}; self.answer=None; decision_started=time.perf_counter(); self.cv.notify_all()
   while self.answer is None and self.error is None and generation==self.generation: self.cv.wait()
   if generation!=self.generation: raise GameCancelled('Game cancelled: a new game was started.')
   if self.error: raise RuntimeError(self.error)
   ans=self.answer; elapsed=time.perf_counter()-decision_started; self.decision_timings.append({'round':getattr(self.game,'round_index',0),'phase':getattr(self.game,'phase','UNKNOWN'),'player':owner,'decision':kind,'seconds':round(elapsed,4),'controller_at_prompt':controller_at_prompt,'taken_over':bool(isinstance(ans,dict) and ans.get('_takeover'))}); self.answer=None; self.prompt=None; self.cv.notify_all(); return ans
 def ask_plan(self,title,data):
  owner=data['player']
  with self.cv:
   generation=getattr(threading.current_thread(),'game_generation',self.generation)
   if generation!=self.generation: raise GameCancelled('Game cancelled: a new game was started.')
   controller_at_prompt=self._controller_for(owner); self.plan_requests[owner]={'kind':'plan','title':title,'data':data,'created':time.time(),'owner':owner}; decision_started=time.perf_counter()
   self.cv.notify_all()
   while owner not in self.plan_answers and self.error is None and generation==self.generation:self.cv.wait()
   if generation!=self.generation:raise GameCancelled('Game cancelled: a new game was started.')
   if self.error:raise RuntimeError(self.error)
   ans=self.plan_answers.pop(owner);elapsed=time.perf_counter()-decision_started;self.decision_timings.append({'round':getattr(self.game,'round_index',0),'phase':'PLANNING','player':owner,'decision':'plan','seconds':round(elapsed,4),'controller_at_prompt':controller_at_prompt,'taken_over':bool(isinstance(ans,dict) and ans.get('_takeover'))});self.plan_requests.pop(owner,None);self.cv.notify_all();return ans
 def _controller_for(self,owner):
  player=next((p for p in (self.game.players if self.game else []) if p.name==owner),None)
  spec=next((x for x in (self.config or {}).get('players',[]) if player and str(x.get('color','')).lower()==player.color),None)
  return (spec or {}).get('control','unknown')
 def submit_plan(self,owner,answer):
  with self.cv:
   if owner not in self.plan_requests:return False,'No planning request is waiting for that team.'
   if owner in self.plan_answers:return False,'That plan has already been submitted.'
   self.plan_answers[owner]=answer;self.cv.notify_all();return True,'ok'
 def snapshot(self):
  with self.cv:
   g=self.game; prompt=self.prompt; plan_requests=dict(self.plan_requests); err=self.error; finished=self.finished; visual=self.visual; auto_execute=self.auto_execute; planning_positions=self.planning_positions; planning_metrics=list(self.planning_metrics[-48:])
   if prompt is None and g is not None and g.phase=='PLANNING' and len(plan_requests)==1:
    prompt=next(iter(plan_requests.values()))
  if g is not None and g.phase=='PLANNING': visual=None
  if g is None:return {'phase':'STARTING','round_index':0,'players':[],'board':{'cells':[],'scoring':{},'barrels':[]},'events':[],'visual':None,'prompt':prompt,'game_over':False,'error':err,'stage':self.stage,'finished':finished,'planning_metrics':list(self.planning_metrics[-48:])}
  players=[]
  execution_order=list(getattr(g,'execution_order',[])) if g.phase in ('PLANNING','EXECUTION') else []
  execution_current=None
  if execution_order:
   execution_current=self.current_action_player or next((p.name for p in execution_order if g.action_cursor.get(p.name,0)<len(g.plans.get(p.name,[]))),None)
  ordered_players=execution_order if execution_order else g.players
  for p in ordered_players:
   prof=g.ai_profiles.get(p.name);spec=next((x for x in (B.config or {}).get('players',[]) if str(x.get('color','')).lower()==p.color),{})
   if spec.get('control')=='human': profile_name=(spec.get('player_name') or 'human').strip() or 'human'
   elif p.name in getattr(g,'agent_labels',{}): profile_name=g.agent_labels[p.name]
   else: profile_name=prof.name if prof else 'Human'
   # Eliminated units are sent to the respawn-zone display immediately.
   unit_rows=[]
   for u in p.units:
    frozen=(planning_positions or {}).get((p.name,u.number)) if g.phase=='PLANNING' else None
    current_position=frozen if g.phase=='PLANNING' and planning_positions is not None else u.position
    pos=list(current_position) if current_position is not None else None
    unit_rows.append({'number':u.number,'position':pos,'ability':u.ability,'alive':u.alive})
   players.append({'name':p.name,'display_name':profile_name,'color':p.color,'profile':profile_name,'points':p.points,'score_red':p.score_by_source.get('red_scoring_space',0),'score_green':p.score_by_source.get('green_scoring_space',0),'score_blue':p.score_by_source.get('blue_scoring_space',0),'energy':p.energy,'kill_track':p.kill_track,'respawn_track':p.respawn_track,'ability_track':p.ability_track,'units':unit_rows,'respawn_zone':[u.number for u in p.respawn_zone if u.position is None]})
  execution_turn=next((i+1 for i,p in enumerate(execution_order) if p.name==execution_current),None) if execution_current else None
  return {'phase':('COMPLETE' if (g.game_over or finished) else g.phase),'round_index':g.round_index,'players':players,'execution_order':[p.name for p in execution_order],'execution_current':execution_current,'execution_turn':execution_turn,'first_bidder':(g.bidding_order()[0].name if getattr(g,'players',None) and hasattr(g,'bidding_order') else None),'current_bidder':self.current_bidder,'bid_order':[{'name':p.name,'display_name':next((x.get('display_name',p.name) for x in players if x.get('name')==p.name),p.name),'color':p.color} for p in (g.bidding_order() if hasattr(g,'bidding_order') else g.players)],'board':{'cells':[list(x) for x in sorted(g.board.cells)],'scoring':{f'{q},{r}':c for (q,r),c in g.board.scoring_colors.items()},'barrels':[f'{q},{r}' for q,r in g.board.barrels],'walls':[[list(a),list(b)] for a,b in sorted(g.board.walls)],'perimeter_walls':[[list(cell),int(edge_index)] for cell,edge_index in getattr(g.board,'perimeter_walls',[])],'starting_spaces':{color:[list(pos) for pos in sorted(positions)] for color,positions in g.board.starting_spaces.items()}},'events':[{'phase':e.phase,'player':e.player,'detail':e.detail,'data':e.data} for e in g.events[-40:]],'visual':(visual if visual and time.time()<visual.get('expires',0) else None),'execution_card':getattr(self,'execution_card',None),'plan_display':getattr(self,'plan_display',None),'bid_slots':([{'number':s.number,'capacity':s.capacity,'card_names':list(s.cards),'owner':s.bidder or 'Open','bid':s.bid_value} for s in sorted(g.bid_slots.values(),key=lambda x:x.number)] if getattr(g,'bid_slots',None) else []),'auto_execute':auto_execute,'prompt':prompt,'game_over':g.game_over or finished,'error':err,'seed':self.seed,'log_path':self.log_path,'stage':self.stage,'finished':finished,'planning_metrics':planning_metrics}
 def submit(self,answer):
  with self.cv:
   if not self.prompt: return False,'No decision is currently waiting.'
   if self.answer is not None:return False,'A choice has already been submitted.'
   self.answer=answer;self.cv.notify_all();return True,'ok'

class BridgeRegistry:
 def __init__(self):
  object.__setattr__(self,'_local',threading.local())
  object.__setattr__(self,'_default',Bridge())
  object.__setattr__(self,'_sessions',{})
  object.__setattr__(self,'_rooms',{})
  object.__setattr__(self,'_last_activity',{})
  object.__setattr__(self,'_lock',threading.RLock())
 def _current(self):
  return getattr(self._local,'bridge',self._default)
 def bind(self,bridge):
  self._local.bridge=bridge
 def create_session(self):
  game_id=uuid.uuid4().hex[:16]
  bridge=Bridge()
  with self._lock:
   self._sessions[game_id]=bridge
   self._last_activity[game_id]=time.time()
  return game_id,bridge
 def get_session(self,game_id=None):
  if not game_id:return self._default
  with self._lock:bridge=self._sessions.get(str(game_id))
  if bridge is None:raise KeyError('Game session not found. It may have expired or the server may have restarted.')
  return bridge
 def touch(self,game_id):
  with self._lock:
   if str(game_id) in self._sessions:self._last_activity[str(game_id)]=time.time();return True
   return False
 def cleanup_expired(self,idle_seconds=3600):
  now=time.time()
  with self._lock:expired=[gid for gid,last in self._last_activity.items() if now-last>=idle_seconds]
  for gid in expired:
   bridge=self.remove_session(gid)
   if bridge is not None:
    with bridge.cv:
     bridge.generation+=1;bridge.finished=True;bridge.started=False;bridge.worker_active=False;bridge.stage='EXPIRED';bridge.error='This game was closed after 60 minutes without player activity.';bridge.cv.notify_all()
    print(f'[Paint Arena] CLEANUP_EXPIRED game_id={gid} idle_seconds={idle_seconds}',flush=True)
  return len(expired)
 def create_room(self,game_id,bridge,human_colors):
  alphabet='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
  with self._lock:
   while True:
    code=''.join(random.choice(alphabet) for _ in range(6))
    if code not in self._rooms:break
   bridge.room_code=code
   bridge.seat_tokens={color:None for color in human_colors}
   host_color=next(iter(human_colors),None);host_token=None
   if host_color:
    host_token=secrets.token_urlsafe(24);bridge.seat_tokens[host_color]=host_token
   else:
    host_color='spectator';host_token=secrets.token_urlsafe(24);bridge.seat_tokens[host_color]=host_token
   bridge.host_token=host_token
   self._rooms[code]=game_id
   self._last_activity[game_id]=time.time()
   return code,host_color,host_token
 def join_room(self,code,color):
  with self._lock:
   game_id=self._rooms.get(str(code).upper());bridge=self._sessions.get(game_id) if game_id else None
   if bridge is None:raise KeyError('Room not found. The game may have ended or the server restarted.')
   if color not in bridge.seat_tokens:raise ValueError('That team is not configured as a human-controlled seat.')
   if bridge.seat_tokens[color] is not None:raise ValueError('That team has already been claimed.')
   token=secrets.token_urlsafe(24);bridge.seat_tokens[color]=token
   self._last_activity[game_id]=time.time()
   return game_id,token
 def remove_session(self,game_id):
  with self._lock:
   bridge=self._sessions.pop(str(game_id),None)
   self._last_activity.pop(str(game_id),None)
   if bridge and bridge.room_code:self._rooms.pop(bridge.room_code,None)
   return bridge
 def __getattr__(self,name):
  return getattr(self._current(),name)
 def __setattr__(self,name,value):
  if name in {'_local','_default','_sessions','_lock'}:object.__setattr__(self,name,value)
  else:setattr(self._current(),name,value)

B=BridgeRegistry()
def human_bid(game,player):
 slots=[]
 for s in sorted(game.bid_slots.values(),key=lambda x:x.number):
  floor=s.bid_value if s.bidder else -1
  slot_legal=[v for v in h.ENGINE.BID_VALUES if v>floor and v<=player.energy]
  slots.append({'number':s.number,'cards':s.capacity,'card_names':list(s.cards),'owner':s.bidder or 'Open','bid':s.bid_value,'legal_bids':slot_legal})
 legal=sorted({v for s in game.bid_slots.values() for v in h.ENGINE.BID_VALUES if v>(s.bid_value if s.bidder else -1) and v<=player.energy})
 if not legal: raise RuntimeError('No legal bid available for human player')
 ans=B.ask('bid','Place your bid',{'slots':slots,'legal_bids':legal,'energy':player.energy,'player':player.name,'color':player.color})
 if ans.get('_takeover'): return None
 slot,bid=int(ans['slot']),int(ans['bid']);s=game.bid_slots[slot];floor=s.bid_value if s.bidder else -1
 if bid not in h.ENGINE.BID_VALUES or bid<=floor or bid>player.energy:raise ValueError('That bid is not legal. Refresh and try again.')
 return slot,bid

def human_plan(game,player):
 hand=Counter(h.SIM.PLAYER_ACTION_DECK);bid=Counter(c.upper() for c in game.bid_cards[player.name]);cards=hand+bid
 card_options=[]
 for card,n in sorted(hand.items()):
  if n: card_options.append({'card':card,'source':'hand','count':n,'label':card.replace('_',' ')+' · Your hand'})
 for card,n in sorted(bid.items()):
  if n: card_options.append({'card':card,'source':'bid','count':n,'label':card.replace('_',' ')+' · Bid card'})
 units=[{'number':u.number,'position':list(u.position) if u.position else None,'ability':u.ability} for u in player.units]
 ans=B.ask_plan('Plan your actions',{'player':player.name,'cards':dict(cards),'card_options':card_options,'units':units,'action_count':game.action_count})
 if isinstance(ans,dict) and ans.get('_takeover'): return False
 actions=[];used=Counter();counts=Counter()
 for x in ans.get('actions',[]):
  card=str(x['card']).upper();source=str(x.get('source','hand')).lower();num=int(x['unit']);used[(card,source)]+=1;counts[num]+=1
  available=hand if source=='hand' else bid
  if card not in available or used[(card,source)]>available[card] or num not in {u.number for u in player.units} or counts[num]>2:raise ValueError('Plan contains an unavailable card/source or invalid unit assignment.')
  actions.append(h.ENGINE.PlannedAction(card,num,card_source=source))
 game.plan(player.name,actions)
 with B.cv:
  B.plan_display={'player':player.name,'color':player.color,'action_count':game.action_count,
                  'card_options':card_options,'units':units,
                  'actions':[{'card':str(x['card']).upper(),'source':str(x.get('source','hand')).lower(),'unit':int(x['unit'])} for x in ans.get('actions',[])]}
  B.plan_displays[player.name]=dict(B.plan_display)
  B.cv.notify_all()
 return True

def human_move(game,player,unit,card):
 paths=h._all_movement_paths(game,unit,card)
 if paths:
  max_len=max((len(x) for x in paths),default=0);paths=[x for x in paths if len(x)==max_len]
 ans=B.ask('move',f'Choose movement for {player.name} Unit {unit.number}',{'unit':unit.number,'card':card,'paths':paths})
 if isinstance(ans,dict) and ans.get('_takeover'): return None
 return list(paths[int(ans['choice'])])

def human_shot(game,player,unit,dice_rate,excluded=None):
 candidates=game._available_shoot_targets(player,unit,dice_rate,excluded)
 if not candidates:return None
 targets=[]
 for chance,_,_,enemy,target in candidates:
  line=game.board.shooting_line(unit.position,target.position);targets.append({'player':enemy.name,'unit':target.number,'pos':list(target.position),'chance':chance,'cover':game.board.behind_cover(line)})
 ans=B.ask('shot',f'Choose a target for {player.name} Unit {unit.number}',{'unit':unit.number,'targets':targets})
 if isinstance(ans,dict) and ans.get('_takeover'): return None
 t=candidates[int(ans['choice'])][3:5];return t[0].name,t[1].number

def human_grenade(game,unit):
 # Use the same walkable-path rule as the simulation engine and AI.
 # Walls and board edges block travel; barrels and occupied hexes do not.
 positions=sorted(game.board.grenade_reachable_positions(unit.position))
 ans=B.ask('grenade',f'Place grenade for Unit {unit.number}',{'positions':[list(x) for x in positions]})
 if isinstance(ans,dict) and ans.get('_takeover'): return None
 pos=tuple(map(int,ans['position']))
 if not game.board.can_place_grenade(unit.position,pos):
  raise ValueError('Grenade location must be reachable within 4 walkable spaces.')
 return pos

def record_ai_planning_metric(generation, round_number, player, planner_kind, started, details=None):
 elapsed = time.perf_counter() - started
 metric = {'round':int(round_number),'player':player.name,'color':player.color,'planner':planner_kind,'seconds':round(elapsed,4)}
 if details: metric['details'] = dict(details)
 with B.cv:
  if generation == B.generation:
   B.planning_metrics.append(metric)
   B.planning_metrics = B.planning_metrics[-48:]
   B.decision_timings.append({'round':int(round_number),'phase':'PLANNING','player':player.name,'decision':'AI planning','seconds':round(elapsed,4),'controller_at_prompt':'ai'})
 print('[Paint Arena][PERF] AI_PLAN ' + json.dumps(metric, separators=(',',':')), flush=True)
 return elapsed

def game_worker(config,seed,generation,bridge=None):
 if bridge is not None:B.bind(bridge)
 def ensure_current():
  if generation!=B.generation: raise GameCancelled('Game cancelled: a new game was started.')
 def set_stage(stage):
  ensure_current()
  with B.cv:
   if generation!=B.generation: raise GameCancelled('Game cancelled: a new game was started.')
   B.stage=stage
   B.cv.notify_all()
  print(f'[Paint Arena] {stage}',flush=True)
 try:
  set_stage('WORKER_STARTED')
  with B.cv:
   B.game_started_at=datetime.datetime.now(datetime.timezone.utc).isoformat();B.game_started_perf=time.perf_counter();B.phase_timings=[];B.decision_timings=[];B.card_plays=[];B.control_history=[];B.round_orders=[]
  rng=random.Random(seed);board_name=config.get('board','keep').lower();layout_file={'keep':'keep_board_setup_v14.json','bloom':'bloom_board_setup_v1.json','whirl':'whirl_board_setup_v1.json','tree':'tree_board_setup_v1.json','funnel':'funnel_board_setup_v1.json','spark':'spark_board_setup_v1.json'}.get(board_name);
  if not layout_file: raise ValueError('Unknown board setup: '+board_name)
  set_stage(f'LOADING_BOARD:{board_name}')
  layout=h.SIM.load_keep_layout_json(str(HERE/layout_file))
  board=h.SIM.HexBoard(cells=layout.cells,walls=layout.walls,barrels=layout.barrels,scoring_colors=layout.scoring_colors,starting_spaces=layout.starting_spaces,perimeter_walls=layout.perimeter_walls,round_scoring=layout.round_scoring,round_scoring_display=layout.round_scoring_display,special_rounds=layout.special_rounds,recommended_players=layout.recommended_players,symmetry=layout.symmetry)
  set_stage('BOARD_LOADED:CREATING_PLAYERS')
  specs=config['players']; n=len(specs)
  for spec in specs:
   if spec.get('control')=='ai' and str(spec.get('profile','')).lower()=='random':
    difficulty=str(spec.get('difficulty','easy')).lower()
    choices=list(HARD_PERSONALITY_LABELS) if difficulty=='hard' else (list(LEDGER_PERSONALITY_LABELS) if difficulty=='medium' else list(h.PROFILES))
    spec['profile']=rng.choice(choices)
  faster_movement=bool(config.get('faster_movement',False))
  if n not in (2,3,4,5,6): raise ValueError('Choose between 2 and 6 players.')
  colors=[x['color'].lower() for x in specs]
  if len(set(colors))!=n: raise ValueError('Team colors must be unique.')
  unit_count={2:5,3:5,4:4,5:3,6:3}[n]
  players=[]
  for spec in specs:
   color=spec['color'].lower();name=team_display_name(color);starts=board.starting_spaces[color]
   if len(starts)<unit_count: raise ValueError(f'{team_display_name(color)} has too few starting spaces for {n} players.')
   # Keep unit numbering consistent across mirrored seats, but spread
   # fewer than five units evenly across the five home spaces.
   initial_positions=h.SIM.initial_starting_positions(board,color,unit_count)
   units=[h.SIM.Unit(name,i+1,initial_positions[i]) for i in range(unit_count)]
   players.append(h.SIM.Player(name,color,energy=5,kill_track=0,respawn_track=32,ability_track=0,units=units))
  B.initial_player_controls={p.name:spec.get('control','ai') for p,spec in zip(players,specs)}
  human_names={p.name for p,spec in zip(players,specs) if spec['control']=='human'}
  hard_names={p.name for p,spec in zip(players,specs) if spec['control']=='ai' and spec['profile'] in LEDGER_PERSONALITY_LABELS}
  hard_profiles={p.name:spec['profile'] for p,spec in zip(players,specs) if spec['control']=='ai' and spec['profile'] in LEDGER_PERSONALITY_LABELS}
  search_names={p.name for p,spec in zip(players,specs) if spec['control']=='ai' and spec['profile'] in HARD_PERSONALITY_LABELS}
  search_profiles={p.name:spec['profile'] for p,spec in zip(players,specs) if spec['control']=='ai' and spec['profile'] in HARD_PERSONALITY_LABELS}
  easy_profiles={p.name:h.PROFILES[spec['profile']] for p,spec in zip(players,specs) if spec['control']=='ai' and spec['profile'] not in LEDGER_PERSONALITY_LABELS and spec['profile'] not in HARD_PERSONALITY_LABELS}
  profiles=dict(easy_profiles)
  external_agents={name:LedgerPersonalityAgent(key.removeprefix('ledger_')) for name,key in hard_profiles.items()}
  search_agents={name:make_hard_search_agent(key.removeprefix('hard_')) for name,key in search_profiles.items()}
  set_stage('CREATING_GAME_ENGINE')
  game=h.ENGINE.PaintArenaGame(board,players,first_player_index=int(config.get('first_player_index',rng.randrange(len(players))))%len(players),rng=rng)
  game.ai_profiles=profiles
  game.faster_movement=faster_movement
  game.external_agent_names=set(hard_names)|set(search_names)
  game.agent_labels={name:LEDGER_PERSONALITY_LABELS[key] for name,key in hard_profiles.items()}
  game.agent_labels.update({name:HARD_PERSONALITY_LABELS[key] for name,key in search_profiles.items()})
  game.external_agents=external_agents
  game.execution_agents=dict(search_agents)
  game.agent_versions={name:ledger_module.get_agent_diagnostics().get('version','submitted') for name in hard_profiles}
  game.agent_versions.update({name:'Hard Search AI '+str(hard_ai_module.AGENT_VERSION) for name in search_profiles})
  def update_player_control(player_name,control):
   player=next((p for p in players if p.name==player_name),None)
   spec=next((x for x in specs if player and str(x.get('color','')).lower()==player.color),None)
   if player is None or spec is None: raise ValueError('Unknown team.')
   if control=='ai':
    profile=spec.get('profile')
    if profile not in h.PROFILES and profile not in LEDGER_PERSONALITY_LABELS and profile not in HARD_PERSONALITY_LABELS:
     difficulty=str(spec.get('difficulty','easy')).lower()
     choices=HARD_PERSONALITY_LABELS if difficulty=='hard' else (LEDGER_PERSONALITY_LABELS if difficulty=='medium' else h.PROFILES)
     profile=next(iter(choices),None)
    if not profile: raise ValueError('No AI profile is available.')
    human_names.discard(player_name);spec['control']='ai';spec['profile']=profile
    bridge.control_history.append({'timestamp':datetime.datetime.now(datetime.timezone.utc).isoformat(),'player':player_name,'color':player.color,'control':control})
    if profile in HARD_PERSONALITY_LABELS:
     hard_names.discard(player_name);hard_profiles.pop(player_name,None);external_agents.pop(player_name,None)
     search_names.add(player_name);search_profiles[player_name]=profile;search_agents[player_name]=make_hard_search_agent(profile.removeprefix('hard_'))
     game.execution_agents=dict(search_agents);game.external_agent_names.add(player_name)
     game.agent_labels[player_name]=HARD_PERSONALITY_LABELS[profile];game.agent_versions[player_name]='Hard Search AI '+str(hard_ai_module.AGENT_VERSION)
    elif profile in LEDGER_PERSONALITY_LABELS:
     search_names.discard(player_name);search_profiles.pop(player_name,None);search_agents.pop(player_name,None);game.execution_agents=dict(search_agents)
     hard_names.add(player_name);hard_profiles[player_name]=profile;external_agents[player_name]=LedgerPersonalityAgent(profile.removeprefix('ledger_'))
     game.external_agent_names.add(player_name);game.agent_labels[player_name]=LEDGER_PERSONALITY_LABELS[profile]
     game.agent_versions[player_name]=ledger_module.get_agent_diagnostics().get('version','submitted');game.external_agents=external_agents
    else:
     hard_names.discard(player_name);hard_profiles.pop(player_name,None);external_agents.pop(player_name,None)
     search_names.discard(player_name);search_profiles.pop(player_name,None);search_agents.pop(player_name,None);game.execution_agents=dict(search_agents)
     game.external_agent_names.discard(player_name);game.agent_labels.pop(player_name,None);game.agent_versions.pop(player_name,None)
     game.ai_profiles[player_name]=h.PROFILES[profile];easy_profiles[player_name]=h.PROFILES[profile]
   elif control=='human':
    spec['control']='human';human_names.add(player_name)
    bridge.control_history.append({'timestamp':datetime.datetime.now(datetime.timezone.utc).isoformat(),'player':player_name,'color':player.color,'control':control})
    hard_names.discard(player_name);hard_profiles.pop(player_name,None);external_agents.pop(player_name,None)
    search_names.discard(player_name);search_profiles.pop(player_name,None);search_agents.pop(player_name,None);game.execution_agents=dict(search_agents)
    game.external_agent_names.discard(player_name);game.agent_labels.pop(player_name,None);game.agent_versions.pop(player_name,None);game.external_agents=external_agents
   else: raise ValueError('Invalid control mode.')
  with B.cv: B.control_update=update_player_control; B.cv.notify_all()
  game.card_value_log=[];game.plan_diagnostic_log=[]
  original_plan=game.plan
  def tracked_plan(player_name,actions):
   result=original_plan(player_name,actions)
   available_cards=Counter(h.SIM.PLAYER_ACTION_DECK)
   available_cards.update(game.bid_cards.get(player_name,[]))
   available_card_counts=dict(available_cards)
   for index,planned in enumerate(actions,1):
    B.card_plays.append({'round':game.round_index,'player':player_name,'action_number':index,'card':str(getattr(planned,'card','')).upper(),'card_source':getattr(planned,'card_source','hand') or 'hand','unit':getattr(planned,'unit_number',None),'available_card_counts':available_card_counts,'status':'planned','planned_at':datetime.datetime.now(datetime.timezone.utc).isoformat()})
   return result
  game.plan=tracked_plan
  game_id=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_'+uuid.uuid4().hex[:8]
  game_log_path=str(Path('playtest_logs')/f'PaintArena_{game_id}_{board_name.title()}_{n}P.json')
  with B.cv:
   if generation!=B.generation: raise GameCancelled('Game cancelled: a new game was started.')
   B.game=game;B.stage='GAME_READY';B.cv.notify_all()
  print('[Paint Arena] GAME_READY',flush=True)
  def choose_move(this,player,unit,card):
   if player.name in human_names:return human_move(this,player,unit,card)
   return original_move(player,unit,card)
  original_move=game._choose_move_path;original_shoot=game._shoot;original_execute=game._execute_action
  active_action_card=None
  movement_animation_preplayed=False
  def publish_visual(vis,delay=1.5):
   ensure_current()
   if not B.auto_execute:return
   animation_started=time.perf_counter()
   if active_action_card: vis.update(active_action_card)
   vis['expires']=time.time()+max(2.0,delay+0.8)
   with B.cv:
    if generation!=B.generation: raise GameCancelled('Game cancelled: a new game was started.')
    B.visual=vis; B.cv.notify_all()
   if not B.batch_mode: time.sleep(delay)
   elapsed=time.perf_counter()-animation_started
   animation_player=B.current_action_player
   if elapsed>0 and animation_player:
    B.decision_timings.append({'round':getattr(B.game,'round_index',0),'phase':'EXECUTION','player':animation_player,'decision':'animation','seconds':round(elapsed,4),'controller_at_prompt':'animation'})
   ensure_current()
  def choose_move(this,player,unit,card):
   nonlocal movement_animation_preplayed
   path=human_move(this,player,unit,card) if player.name in human_names else original_move(player,unit,card)
   if path is None:path=original_move(player,unit,card)
   if path and unit.position is not None and B.auto_execute:
    full_path=[list(unit.position)]+[list(x) for x in path]
    if len(full_path)>1 and full_path[-1]!=full_path[0]:
     movement_animation_preplayed=True
     publish_visual({'kind':'move','player':player.name,'unit':unit.number,'path':full_path},2.25)
   return path
  deferred_eliminated_units=[]
  shot_animation_preplayed=False
  def shoot(this,player,unit,target_name=None,target_no=None,dice_rate=1,excluded=None):
   nonlocal shot_animation_preplayed
   if player.name in human_names:
    selected=human_shot(this,player,unit,dice_rate,excluded)
    if selected is None:
     available=this._available_shoot_targets(player,unit,dice_rate,excluded)
     if available:target_name,target_no=available[0][3].name,available[0][4].number
     else:return None
    else:target_name,target_no=selected
   target_obj=None
   if target_name is None or target_no is None:
    available=this._available_shoot_targets(player,unit,dice_rate,excluded)
    if available:
     target_name,target_no=available[0][3].name,available[0][4].number
   if target_name is not None and target_no is not None:
    target_owner=next((pp for pp in this.players if pp.name==target_name),None)
    target_obj=next((uu for uu in target_owner.units if uu.number==target_no),None) if target_owner else None
   if target_obj is not None and unit.position is not None and target_obj.position is not None:
    publish_visual({'kind':'shot','player':player.name,'unit':unit.number,'from':list(unit.position),'to':list(target_obj.position),'stage':'aim','target':f'{target_name}:{target_no}'},1.5)
   target_position_before=tuple(target_obj.position) if target_obj is not None and target_obj.position is not None else None
   event_start=len(this.events)
   result=original_shoot(player,unit,target_name,target_no,dice_rate,excluded)
   shot=next((ev for ev in reversed(this.events[event_start:]) if ev.detail=='Shot resolved'),None)
   if shot and bool((shot.data or {}).get('killed')) and target_obj is not None and target_obj.position is None and target_position_before is not None:
    target_obj.position=target_position_before
    deferred_eliminated_units.append(target_obj)
   if shot:
    shot_animation_preplayed=True
    d=shot.data or {}; base={'kind':'shot','player':player.name,'unit':unit.number,'from':list(d.get('shooter_position') or []),'to':list(d.get('target_position') or []),'target':d.get('target'),'target_key':f'{target_name}:{target_no}','action_card':(active_action_card or {}).get('action_card','SHOOT'),'action_color':(active_action_card or {}).get('action_color','#16a34a')}
    faces=list(d.get('faces') or [])
    dice_results=[]
    for die_index,face in enumerate(faces,1):
     dice_results.append(face)
     publish_visual(dict(base,stage='die',face=face,die_index=die_index,die_total=len(faces),dice_results=list(dice_results)),0.5)
    publish_visual(dict(base,stage='result',hit=bool(d.get('hit')),blocked=bool(d.get('blocked_face_caused_miss')),dice_results=list(dice_results)),1.5)
    # Quick Shot resolves its second target only after the first target has been
    # removed from the board display as well as from the game state.
    if active_action_card and active_action_card.get('action_card')=='QUICK_SHOT' and bool(d.get('killed')) and target_obj is not None:
     target_obj.position=None
     if target_obj in deferred_eliminated_units: deferred_eliminated_units.remove(target_obj)
   return result
  game._choose_move_path=__import__('types').MethodType(choose_move,game)
  game._shoot=__import__('types').MethodType(shoot,game)
  def step_execute(this,player,action):
   nonlocal active_action_card, movement_animation_preplayed, shot_animation_preplayed
   movement_animation_preplayed=False
   shot_animation_preplayed=False
   ensure_current()
   with B.cv:
    B.current_action_player=player.name; B.cv.notify_all()
   unit=this._unit(player,action.unit_number)
   team_key={'yellow':'tan','orange':'brown'}.get(str(player.color).lower(),str(player.color).lower())
   card_name=action.card.upper()
   card_source=getattr(action,'card_source','hand') or 'hand'
   if card_source=='bid': card_asset=f'/assets/cards/bid_{card_name.lower()}.webp'
   else: card_asset=f'/assets/cards/hand_{team_key}_{card_name.lower()}.webp'
   action_color={'STEP':'#e000d8','WALK':'#e53935','RUN':'#f2d21b','DIVE':'#f28c28','MOVE_AND_SHOOT':'#8b5cf6','SHOOT_AND_MOVE':'#808000','SHOOT':'#16a34a','QUICK_SHOT':'#0d9488','GRENADE':'#14532d'}.get(card_name,'#16a34a')
   active_action_card={'card_image':card_asset,'unit_tile_image':f'/assets/tiles/{team_key}_{unit.number}.webp','action_card':card_name,'action_color':action_color,
                       'card_label':f'{team_display_name(player.color)} · {card_name.replace("_"," ")}' + (' · Bid card' if card_source=='bid' else ' · Hand card')}
   with B.cv:
    B.execution_card=dict(active_action_card,player=player.name,unit=unit.number); B.cv.notify_all()
    play=next((x for x in B.card_plays if x.get('round')==this.round_index and x.get('player')==player.name and x.get('unit')==unit.number and x.get('card')==card_name and x.get('status')=='planned'),None)
    if play: play.update({'status':'executed','used_for_respawn':bool(unit in player.respawn_ready),'executed_at':datetime.datetime.now(datetime.timezone.utc).isoformat()})
   if not B.auto_execute and player.name in human_names: B.ask('step','Execution paused · review the next action',{'player':player.name,'card':action.card.upper(),'unit':action.unit_number,'action_number':this.action_cursor[player.name]+1,'actions_for_player':len(this.plans[player.name])})
   if player.name in human_names and unit in player.respawn_ready:
    available=sorted(set(this.board.starting_spaces.get(player.color,set()))-this.occupied())
    if available:
     choice=B.ask('respawn',f'Choose a starting space for {player.name} Unit {unit.number}',{'player':player.name,'unit':unit.number,'spaces':[list(pos) for pos in available]})
     chosen=tuple(map(int,choice.get('position',[]))) if not (isinstance(choice,dict) and choice.get('_takeover')) else None
     if chosen is not None and chosen not in available:
      raise ValueError('Choose one of your own vacant starting spaces to respawn.')
     # Keep the unit in respawn_ready until the engine consumes this action.
     # The engine places it here and returns before resolving the assigned card.
     if chosen is not None: action.respawn_position=chosen
   if player.name in human_names and action.card.upper()=='GRENADE' and unit.alive and unit.position is not None and unit not in player.respawn_ready:
    action.grenade_token=human_grenade(this,unit)
   card_name=action.card.upper()
   ability_note=None
   if unit.ability=='FAST' and card_name=='WALK': ability_note='FAST ability: Walk can move up to 2 spaces'
   elif unit.ability=='STAMINA' and card_name in ('WALK','RUN','DIVE','STEP','MOVE_AND_SHOOT','SHOOT_AND_MOVE'): ability_note='STAMINA ability: gain +1 energy from this move'
   elif unit.ability=='ACCURACY' and card_name in ('SHOOT','QUICK_SHOT','MOVE_AND_SHOOT','SHOOT_AND_MOVE'): ability_note='ACCURACY ability: improves this unit’s shooting'
   with B.cv:
    B.visual={'kind':'action_card','player':player.name,'unit':unit.number,**active_action_card,'expires':time.time()+3.0}
    B.cv.notify_all()
   ensure_current()
   before=list(unit.position) if unit.position is not None else None; positions_before={f'{pp.name}:{uu.number}':list(uu.position) for pp in this.players for uu in pp.units if uu.position is not None}; event_start=len(this.events); token=list(action.grenade_token) if action.grenade_token is not None else None
   result=original_execute(player,action); vis=None
   for ev in this.events[event_start:]:
    d=ev.data or {}
    if ev.detail=='Movement action resolved':
     # The unit was animated along its route inside choose_move before the engine committed its new position.
     pass
    elif ev.detail=='Shot resolved':
     vis={'kind':'shot','player':player.name,'unit':unit.number,'from':list(d.get('shooter_position') or before or []),'to':list(d.get('target_position') or []),'hit':bool(d.get('hit')),'target':d.get('target')}
    elif ev.detail=='Grenade resolved':
     at=d.get('token') or token
     if at is not None: vis={'kind':'grenade','player':player.name,'unit':unit.number,'actor_at':list(before) if before is not None else None,'at':list(at),'results':d.get('results',{})}
   new_events=this.events[event_start:]
   grenade_event=next((ev for ev in new_events if ev.detail=='Grenade resolved'),None)
   if grenade_event:
    d=grenade_event.data or {}
    # Keep grenade-eliminated units visible at their last board positions while
    # the grenade's target/dice/result sequence is shown. Their game-state
    # elimination is already recorded; this is a temporary display hold only.
    retained_grenade_units=[]
    for target_key,detail in (d.get('details') or {}).items():
     if not detail.get('hit') or not detail.get('position'): continue
     owner_name,_,unit_text=target_key.rpartition(':')
     owner=next((pp for pp in this.players if pp.name==owner_name),None)
     target_unit=next((uu for uu in owner.units if str(uu.number)==unit_text),None) if owner else None
     if target_unit is not None and target_unit.position is None:
      target_unit.position=tuple(detail['position'])
      retained_grenade_units.append(target_unit)
      deferred_eliminated_units.append(target_unit)
    try:
     if B.auto_execute:
      at=list(d.get('token') or token or before or [])
      throw_from=list(d.get('thrower_position') or before or [])
      # First show the throw direction, then animate the grenade tile from the thrower to its landing hex.
      publish_visual({'kind':'grenade','player':player.name,'unit':unit.number,
                      'actor_at':throw_from,'from':throw_from,'to':at,'at':at,
                      'stage':'throw'},0.55)
      publish_visual({'kind':'grenade','player':player.name,'unit':unit.number,
                      'actor_at':throw_from,'from':throw_from,'to':at,'at':at,
                      'stage':'flight'},2.0)
      publish_visual({'kind':'grenade','player':player.name,'unit':unit.number,
                      'actor_at':throw_from,'at':at,'stage':'land'},0.35)
      # Mark every unit in the blast and draw all grenade-to-unit lines together before resolving dice.
      blast_targets=[]
      for target_key,detail in (d.get('details') or {}).items():
       target_pos=detail.get('position')
       if target_pos is not None:
        blast_targets.append({'key':target_key,'pos':list(target_pos)})
      if blast_targets:
       publish_visual({'kind':'grenade','player':player.name,'unit':unit.number,
                       'at':at,'stage':'trails','targets':blast_targets,'show_targets':False},1.0)
       publish_visual({'kind':'grenade','player':player.name,'unit':unit.number,
                       'at':at,'stage':'mark_targets','targets':blast_targets,'show_targets':True,'resolved_targets':[]},0.45)
      # Resolve each affected unit separately, one target at a time.
      resolved_targets=[]
      for target in blast_targets:
       target_key=target['key'];target_pos=target['pos'];detail=(d.get('details') or {}).get(target_key,{})
       faces=list(detail.get('faces') or [])
       publish_visual({'kind':'grenade','player':player.name,'unit':unit.number,
                       'at':at,'from':at,'to':target_pos,'stage':'target',
                       'target':target_key,'targets':blast_targets,'show_targets':True,'resolved_targets':resolved_targets,'dice_results':[],'dice_total':detail.get('dice',len(faces))},0.55)
       dice_results=[]
       for die_index,face in enumerate(faces,1):
        dice_results.append(face)
        publish_visual({'kind':'grenade','player':player.name,'unit':unit.number,
                        'at':at,'from':at,'to':target_pos,'stage':'die','face':face,
                        'die_index':die_index,'die_total':len(faces),
                        'dice_results':list(dice_results),'target':target_key,'targets':blast_targets,'show_targets':True,'resolved_targets':resolved_targets},0.45)
       blocked=bool(not detail.get('hit') and 'BLOCKED' in str(detail.get('reason','')).upper() and 'NO' not in faces)
       publish_visual({'kind':'grenade','player':player.name,'unit':unit.number,
                       'at':at,'from':at,'to':target_pos,'stage':'result',
                       'hit':bool(detail.get('hit')),'blocked':blocked,
                       'dice_results':list(dice_results),'target':target_key,'targets':blast_targets,'show_targets':True,'resolved_targets':resolved_targets+[target_key]},0.8)
       if detail.get('hit'):
        owner_name,_,unit_text=target_key.rpartition(':')
        target_owner=next((pp for pp in this.players if pp.name==owner_name),None)
        target_unit=next((uu for uu in target_owner.units if str(uu.number)==unit_text),None) if target_owner else None
        if target_unit is not None:
         target_unit.position=None
         if target_unit in deferred_eliminated_units: deferred_eliminated_units.remove(target_unit)
    finally:
     pass
   for ev in new_events:
    d=ev.data or {}
    if ev.detail=='Movement action resolved':
     gained=int(d.get('energy_gained',0) or 0)
     if gained>0:
      symbols=[]
      if unit.ability=='STAMINA':
       symbols.append('/assets/ui/track_energy.webp')
      if action.card.upper()=='STEP':
       symbols.append('/assets/ui/gain_energy_step.webp')
       if unit.ability=='SMART': symbols.append('/assets/ui/gain_energy_smart.webp')
      if symbols:
       vis={'kind':'symbol','player':player.name,'unit':unit.number,
            'actor_at':list(unit.position) if unit.position is not None else before,'symbols':symbols}
    elif ev.detail=='Energy gained':
     symbols=[]
     card=action.card.upper()
     if card=='REST': symbols.append('/assets/ui/gain_energy_rest.webp')
     elif card=='THINK': symbols.append('/assets/ui/gain_energy_think.webp')
     if unit.ability=='SMART': symbols.append('/assets/ui/gain_energy_smart.webp')
     if symbols:
      vis={'kind':'symbol','player':player.name,'unit':unit.number,
           'actor_at':list(unit.position) if unit.position is not None else before,'symbols':symbols}
    elif ev.detail=='Ability acquired':
     ability_key=str(d.get('ability','')).lower()
     vis={'kind':'symbol','player':player.name,'unit':unit.number,
          'actor_at':list(unit.position) if unit.position is not None else before,
          'symbols':['/assets/ui/ability_'+ability_key+'.png']}
    elif ev.detail=='Flag scored':
     vis={'kind':'symbol','player':player.name,'unit':unit.number,
          'actor_at':list(unit.position) if unit.position is not None else before,
          'symbols':['/assets/ui/gain_points_flag.webp']}
    elif ev.detail.startswith('Respawn action consumed'):
     vis={'kind':'symbol','player':player.name,'unit':unit.number,
          'actor_at':list(unit.position) if unit.position is not None else None,
          'symbols':['/assets/ui/track_respawn.webp']}
    elif ev.detail=='Shot resolved':
     vis={'kind':'shot','player':player.name,'unit':unit.number,'stage':'result',
          'from':list(d.get('shooter_position') or before or []),
          'to':list(d.get('target_position') or []),'hit':bool(d.get('hit')),
          'blocked':bool(d.get('blocked_face_caused_miss')),'target':d.get('target')}
    elif ev.detail=='Grenade resolved':
     at=d.get('token') or token
     if at is not None:
      vis={'kind':'grenade','player':player.name,'unit':unit.number,
           'stage':'land','actor_at':list(before) if before is not None else None,
           'at':list(at),'results':d.get('results',{})}
   # Deliberately no text fallback over units; use symbol/dice graphics only.
   if active_action_card and vis: vis.update(active_action_card)
   # _shoot already displayed each shot at the point it occurred. Replaying the
   # final shot here would make SHOOT_AND_MOVE appear to shoot after moving.
   if shot_animation_preplayed and vis and vis.get('kind')=='shot': vis=None
   if vis and not grenade_event:
    vis['expires']=time.time()+2.5
    with B.cv: B.visual=vis; B.cv.notify_all()
   action_animation_delay=0.5 if movement_animation_preplayed and not vis else (2.0 if vis and vis.get('kind')=='symbol' else 2.5)
   action_animation_started=time.perf_counter()
   if not B.batch_mode: time.sleep(action_animation_delay)
   action_animation_elapsed=time.perf_counter()-action_animation_started
   if action_animation_elapsed>0:
    B.decision_timings.append({'round':this.round_index,'phase':'EXECUTION','player':player.name,'decision':'animation','seconds':round(action_animation_elapsed,4),'controller_at_prompt':'animation'})
   for eliminated_unit in deferred_eliminated_units:
    eliminated_unit.position=None
   deferred_eliminated_units.clear()
   active_action_card=None
   with B.cv:
    B.current_action_player=None; B.cv.notify_all()
   return result
  game._execute_action=__import__('types').MethodType(step_execute,game)
  for _ in range(8):
   ensure_current()
   set_stage(f'ROUND_{_+1}_START')
   round_order={'round':game.round_index+1,'player_order':[p.name for p in game.players],'bid_order':[],'execution_order':[]}
   B.round_orders.append(round_order)
   # Same calibrated v2.8 bidding policy for AI seats; human seats choose interactively.
   phase_started=time.perf_counter();game.begin_bidding();game._v26_profiles=dict(easy_profiles);queue=list(game.bidding_order());turns=0
   while not game.bidding_complete():
    turns+=1
    if turns>300:raise RuntimeError('Auction exceeded 300 bids.')
    if not queue:queue=[p for p in game.bidding_order() if not any(s.bidder==p.name for s in game.bid_slots.values())]
    player=queue.pop(0)
    round_order['bid_order'].append(player.name)
    with B.cv: B.current_bidder=player.name; B.cv.notify_all()
    if any(s.bidder==player.name for s in game.bid_slots.values()):continue
    choice=None
    if player.name in human_names:
     human_choice=human_bid(game,player)
     if human_choice is not None: choice=human_choice
    if choice is None and (player.name in hard_names or player.name in search_names):
     agent=search_agents.get(player.name) or external_agents[player.name]
     choice=agent.choose_bid_for_player(game,player)
     if choice is None:
      if any(s.bidder==player.name for s in game.bid_slots.values()): continue
      raise RuntimeError(f'{player.name} ({game.agent_labels[player.name]}) returned no bid while not holding a slot.')
    elif choice is None:
     choice=h.CALIBRATED.choose_bid_for_player(game,player,easy_profiles[player.name])
     if choice is None:raise RuntimeError(f'{player.name} cannot afford any available slot.')
    slot_no,bid=choice
    displaced=game.bid_slots[slot_no].bidder;game.place_bid(player.name,slot_no,bid)
    if player.name not in human_names and not B.batch_mode: time.sleep(1.0)
    if displaced:queue.append(game.by_name[displaced])
   B.phase_timings.append({'round':game.round_index,'phase':'BIDDING','seconds':round(time.perf_counter()-phase_started,4)})
   game.finalize_bidding()
   with B.cv: B.current_bidder=None; B.plan_display=None; B.plan_displays.clear(); B.cv.notify_all()
   # Planning is advisory only: preserve the live board positions while each AI
   # evaluates its plan. Some planner implementations may simulate candidate moves.
   planning_positions={(pp.name,uu.number):tuple(uu.position) if uu.position is not None else None for pp in players for uu in pp.units}
   with B.cv:
    B.visual=None; B.planning_positions=planning_positions; B.cv.notify_all()
   phase_started=time.perf_counter();human_plan_threads=[];human_plan_errors=[]
   def run_human_plan(human_player):
    # B uses thread-local session binding; each planning worker must bind the
    # same game bridge or it will accidentally wait on the default session.
    if bridge is not None:B.bind(bridge)
    try:
     submitted=human_plan(game,human_player)
     if not submitted:
      if human_player.name in hard_names or human_player.name in search_names:
       agent=search_agents.get(human_player.name) or external_agents[human_player.name];plan_started=time.perf_counter();planned_actions=agent.plan_actions_for_player(game,human_player);diagnostics=getattr(agent,'last_diagnostics',{}) if human_player.name in search_names else getattr(ledger_module,'_LAST_PLAN_DIAGNOSTICS',{});planner=('hard_search_v'+str(hard_ai_module.AGENT_VERSION)) if human_player.name in search_names else 'external_'+str(getattr(agent,'personality','ledger'));record_ai_planning_metric(generation,game.round_index,human_player,planner,plan_started,diagnostics);game.plan(human_player.name,planned_actions)
      else:
       plan_started=time.perf_counter();h._ai_plan(game,human_player,easy_profiles[human_player.name]);record_ai_planning_metric(generation,game.round_index,human_player,'calibrated_v2.8',plan_started,{'planner_total_seconds':round(time.perf_counter()-plan_started,6),'stage_detail':'takeover during planning'})
    except Exception as plan_error:
     human_plan_errors.append(plan_error)
     with B.cv:B.error=str(plan_error);B.cv.notify_all()
   for player in players:
    ensure_current()
    if player.name in human_names:
     thread=threading.Thread(target=run_human_plan,args=(player,),daemon=True,name='PaintArenaPlan-'+player.color)
     thread.game_generation=generation;thread.start();human_plan_threads.append(thread)
   for player in players:
    ensure_current()
    if player.name in human_names:continue
    if player.name in hard_names or player.name in search_names:
     agent=search_agents.get(player.name) or external_agents[player.name]
     plan_started=time.perf_counter()
     planned_actions=agent.plan_actions_for_player(game,player)
     diagnostics=getattr(agent,'last_diagnostics',{}) if player.name in search_names else getattr(ledger_module,'_LAST_PLAN_DIAGNOSTICS',{})
     planner=('hard_search_v'+str(hard_ai_module.AGENT_VERSION)) if player.name in search_names else 'external_'+str(getattr(agent,'personality','ledger'))
     record_ai_planning_metric(generation,game.round_index,player,planner,plan_started,diagnostics)
     game.plan(player.name,planned_actions)
    else:
     plan_started=time.perf_counter()
     h._ai_plan(game,player,easy_profiles[player.name])
     record_ai_planning_metric(generation,game.round_index,player,'calibrated_v2.8',plan_started,{'planner_total_seconds':round(time.perf_counter()-plan_started,6),'stage_detail':'calibrated planner is a single wrapped call'})
   for thread in human_plan_threads:thread.join()
   if human_plan_errors:raise human_plan_errors[0]
   B.phase_timings.append({'round':game.round_index,'phase':'PLANNING','seconds':round(time.perf_counter()-phase_started,4)})
   with B.cv:B.plan_requests.clear();B.plan_answers.clear();B.cv.notify_all()
   for pp in players:
    for uu in pp.units:uu.position=planning_positions[(pp.name,uu.number)]
   with B.cv:
    B.planning_positions=None; B.cv.notify_all()
   phase_started=time.perf_counter();game.start_execution();round_order['execution_order']=[p.name for p in getattr(game,'execution_order',[])];game.execute_round_actions();B.phase_timings.append({'round':game.round_index,'phase':'EXECUTION','seconds':round(time.perf_counter()-phase_started,4)});phase_started=time.perf_counter();before_scores={p.name:p.points for p in players};before_sources={p.name:dict(p.score_by_source) for p in players};game.score_round();B.phase_timings.append({'round':game.round_index,'phase':'SCORING','seconds':round(time.perf_counter()-phase_started,4)})
   def score_breakdown(player):
    now=player.score_by_source;before=before_sources[player.name]
    delta=lambda key:now.get(key,0)-before.get(key,0)
    return {'red':delta('red_scoring_space'),'green':delta('green_scoring_space'),'blue':delta('blue_scoring_space'),'energy':delta('special_energy'),'kill':delta('special_kill'),'respawn':delta('special_respawn'),'ability':delta('special_ability')}
   with B.cv: B.visual=None; B.cv.notify_all()
   B.log_path=game_log_path;save_configured_log(game,seed,B.log_path,board_name,game_id);summary=[{'player':p.name,'color':p.color,'round_points':p.points-before_scores[p.name],'points':p.points,'breakdown':score_breakdown(p)} for p in game.standings()];summary_answer=B.ask('round_summary','Round scoring summary',{'round':game.round_index,'standings':summary});
   if not summary_answer.get('yes',False): break
   game.score_and_cleanup()
   if game.game_over:
    # Persist the completed result before showing a prompt that may be left open
    # or abandoned by every player. The summary is only a shared acknowledgment.
    save_configured_log(game,seed,B.log_path,board_name,game_id)
    standings=[{'player':p.name,'color':p.color,'points':p.points,'energy':p.energy,'breakdown':{'red':p.score_by_source.get('red_scoring_space',0),'green':p.score_by_source.get('green_scoring_space',0),'blue':p.score_by_source.get('blue_scoring_space',0),'energy':p.score_by_source.get('special_energy',0),'kill':p.score_by_source.get('special_kill',0),'respawn':p.score_by_source.get('special_respawn',0),'ability':p.score_by_source.get('special_ability',0)}} for p in game.standings()]
    B.ask('game_summary','Game end summary',{'standings':standings,'result':('Winner: '+game.winner().name if game.winner() else 'Tie game')})
    break
   # Round summary already provided the continue/stop decision.
 except GameCancelled:
  print(f'[Paint Arena] WORKER_CANCELLED generation={generation}',flush=True)
 except Exception as e:
  import traceback
  details=f'{type(e).__name__}: {e}\\n'+traceback.format_exc()
  print('[Paint Arena] WORKER_ERROR\\n'+details,flush=True)
  with B.cv:
   if generation==B.generation:
    B.error=details
    B.started=False
    B.stage='ERROR'
    B.cv.notify_all()
 finally:
  with B.cv:
   if generation==B.generation:
    B.finished=True
    B.worker_active=False
    B.prompt=None
    B.plan_requests.clear();B.plan_answers.clear()
    if B.stage!='ERROR': B.stage='FINISHED'
    B.cv.notify_all()
  print(f'[Paint Arena] WORKER_EXIT generation={generation}',flush=True)


class BatchSimulationManager:
 def __init__(self):
  self.lock=threading.RLock();self.thread=None;self.stop_event=threading.Event();self.current_bridge=None
  self.state={'running':False,'status':'idle','total':0,'completed':0,'failed':0,'wins':{},'score_totals':{},'score_counts':{},'personality_stats':{},'head_to_head':{},'ties':0,'games':[],'started_at':None,'finished_at':None,'error':None}
 def snapshot(self):
  with self.lock:
   result=dict(self.state);result['wins']=dict(self.state['wins']);result['games']=list(self.state['games']);totals=self.state.get('score_totals',{});counts=self.state.get('score_counts',{});result['average_scores']={c:round(totals[c]/counts[c],2) for c in totals if counts.get(c)};current_bridge=self.current_bridge
   result['personality_stats']={}
   for key,row in self.state.get('personality_stats',{}).items():
    played=row.get('played',0);result['personality_stats'][key]={**row,'win_rate':round(100*row.get('wins',0)/played,1) if played else 0,'average_score':round(row.get('points',0)/played,2) if played else 0}
   result['head_to_head']=dict(self.state.get('head_to_head',{}))
   result['context_stats']=dict(self.state.get('context_stats',{}))
  if current_bridge is not None:
   with current_bridge.cv:
    live_game=current_bridge.game;live_stage=current_bridge.stage
   if live_game is not None:
    result['current_round']=min(8,int(getattr(live_game,'round_index',0) or 0)+1);result['current_phase']=getattr(live_game,'phase','STARTING')
   else:
    result['current_round']=None;result['current_phase']=live_stage or 'STARTING'
  else:
   result['current_round']=None;result['current_phase']=None
  return result
 def start(self,payload):
  boards=[str(x).lower() for x in payload.get('boards',[]) if str(x).lower() in ('keep','bloom','whirl','tree','funnel','spark')]
  counts=sorted({int(x) for x in payload.get('player_counts',[]) if str(x).isdigit() and 2<=int(x)<=6})
  colors=[str(x).lower() for x in payload.get('colors',[]) if str(x).lower() in ('blue','red','yellow','green','orange','white')]
  games=max(1,min(500,int(payload.get('games',10))))
  difficulty=str(payload.get('difficulty','medium')).lower();profiles=[str(x).lower() for x in payload.get('profiles',[]) if str(x).lower()!='random']
  if not boards or not counts:return False,'Choose at least one board and player count.'
  if not colors or len(set(colors))!=len(colors) or any(n>len(colors) for n in counts):return False,'Select enough unique team colors for every selected player count.'
  if difficulty not in ('easy','medium','hard','mixed'):return False,'Invalid AI difficulty. Choose Easy, Medium, Hard, or Any difficulty mix.'
  allowed=(set(h.PROFILES)|set(HARD_PERSONALITY_LABELS)|set(LEDGER_PERSONALITY_LABELS)) if difficulty=='mixed' else (set(HARD_PERSONALITY_LABELS) if difficulty=='hard' else (set(LEDGER_PERSONALITY_LABELS) if difficulty=='medium' else set(h.PROFILES)))
  profiles=list(dict.fromkeys(p for p in profiles if p in allowed))
  if len(profiles)<2:return False,'Select at least two AI personalities for a tournament.'
  if any(n>len(profiles) for n in counts):return False,'Select at least as many personalities as the largest player count.'
  color_combinations={n:list(itertools.combinations(colors,n)) for n in counts};profile_combinations={n:list(itertools.combinations(profiles,n)) for n in counts}
  if any(not profile_combinations[n] for n in counts):return False,'No valid personality combinations are available for the selected player counts.'
  combo_indices={n:0 for n in counts};profile_appearances={n:{p:0 for p in profiles} for n in counts};profile_board_appearances={n:{(p,b):0 for p in profiles for b in boards} for n in counts};profile_pair_appearances={n:{} for n in counts};profile_tie_cursor={n:0 for n in counts};count_game_indices={n:0 for n in counts};configs=[]
  for i in range(games):
   n=counts[i%len(counts)];board=boards[i%len(boards)]
   color_options=color_combinations[n];base=list(color_options[combo_indices[n]%len(color_options)]);combo_indices[n]+=1
   color_offset=i%len(base);selected_colors=base[color_offset:]+base[:color_offset]
   profile_options=profile_combinations[n]
   # Choose the matchup that best balances overall appearances, this board, and
   # repeated head-to-head pairings. Rotate ties so list order does not dominate.
   cursor=profile_tie_cursor[n]%len(profile_options)
   ordered_options=profile_options[cursor:]+profile_options[:cursor]
   def profile_balance_score(combo):
    projected={p:profile_appearances[n][p]+(1 if p in combo else 0) for p in profiles}
    pair_keys=[tuple(sorted(pair)) for pair in itertools.combinations(combo,2)]
    board_load=sum(profile_board_appearances[n][(p,board)] for p in combo)
    pair_load=sum(profile_pair_appearances[n].get(pair,0) for pair in pair_keys)
    pair_peak=max((profile_pair_appearances[n].get(pair,0) for pair in pair_keys),default=0)
    return (max(projected.values()),sum(v*v for v in projected.values()),board_load,pair_peak,pair_load)
   selected_profiles=list(min(ordered_options,key=profile_balance_score))
   chosen_index=ordered_options.index(tuple(selected_profiles))
   profile_tie_cursor[n]=(cursor+chosen_index+1)%len(profile_options)
   for p in selected_profiles:
    profile_appearances[n][p]+=1
    profile_board_appearances[n][(p,board)]+=1
   for pair in itertools.combinations(selected_profiles,2):
    pair=tuple(sorted(pair));profile_pair_appearances[n][pair]=profile_pair_appearances[n].get(pair,0)+1
   game_index=count_game_indices[n];count_game_indices[n]+=1
   profile_offset=game_index%len(selected_profiles);selected_profiles=selected_profiles[profile_offset:]+selected_profiles[:profile_offset]
   players=[{'color':color,'control':'ai','difficulty':('hard' if selected_profiles[pos] in HARD_PERSONALITY_LABELS else ('medium' if selected_profiles[pos] in LEDGER_PERSONALITY_LABELS else 'easy')) if difficulty=='mixed' else difficulty,'profile':selected_profiles[pos]} for pos,color in enumerate(selected_colors)]
   configs.append({'board':board,'players':players,'first_player_index':game_index%len(selected_colors),'faster_movement':False})
  with self.lock:
   if self.state.get('running'):return False,'A batch is already running.'
   self.stop_event.clear();self.current_bridge=None
   self.state={'running':True,'status':'starting','total':games,'completed':0,'failed':0,'wins':{},'score_totals':{},'score_counts':{},'personality_stats':{},'head_to_head':{},'context_stats':{},'ties':0,'games':[],'started_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'finished_at':None,'error':None}
   self.thread=threading.Thread(target=self._run,args=(configs,),daemon=True,name='PaintArenaBatch');self.thread.start()
  return True,'Batch started.'
 def _run(self,configs):
  try:
   for index,config in enumerate(configs,1):
    if self.stop_event.is_set():break
    seed=random.SystemRandom().randint(100000000,999999999)
    bridge=Bridge();bridge.batch_mode=True;bridge.generation=1;bridge.started=True;bridge.worker_active=True;bridge.finished=False;bridge.seed=seed;bridge.config=config;bridge.auto_execute=True;bridge.stage='BATCH_STARTING'
    with self.lock:self.current_bridge=bridge;self.state['status']=f'Game {index} of {len(configs)}'
    worker=threading.Thread(target=game_worker,args=(config,seed,1,bridge),daemon=True,name=f'PaintArenaBatchGame-{index}')
    worker.game_generation=1;worker.start()
    while worker.is_alive():
     worker.join(0.25)
     if self.stop_event.is_set():
      with bridge.cv:bridge.generation+=1;bridge.cv.notify_all()
    game=bridge.game
    if bridge.error or not (game and game.game_over):
     row={'number':index,'board':config['board'],'players':[p['color'] for p in config['players']],'status':'stopped' if self.stop_event.is_set() else 'failed','error':str(bridge.error or 'Game did not complete')[:500]}
     with self.lock:
      self.state['games'].append(row)
      if row['status']=='failed':self.state['failed']+=1
    else:
     winner=game.winner();standings=[{'player':p.name,'color':p.color,'points':p.points} for p in game.standings()]
     profile_by_color={p['color']:p['profile'] for p in config['players']}
     row={'number':index,'board':config['board'],'players':[p['color'] for p in config['players']],'profiles':profile_by_color,'status':'complete','winner':winner.color if winner else 'TIE','winner_profile':profile_by_color.get(winner.color) if winner else None,'standings':standings,'rounds':game.round_index}
     with self.lock:
      self.state['games'].append(row);self.state['completed']+=1
      if winner:self.state['wins'][winner.color]=self.state['wins'].get(winner.color,0)+1
      else:self.state['ties']+=1
      for standing in standings:
       color=standing['color'];self.state['score_totals'][color]=self.state['score_totals'].get(color,0)+standing['points'];self.state['score_counts'][color]=self.state['score_counts'].get(color,0)+1
       personality=profile_by_color.get(color)
       if personality:
        stat=self.state['personality_stats'].setdefault(personality,{'played':0,'wins':0,'points':0,'ties':0})
        stat['played']+=1;stat['points']+=standing['points']
        if winner and winner.color==color:stat['wins']+=1
        elif not winner:stat['ties']+=1
      profile_group=','.join(sorted(profile_by_color.values()))
      for standing in standings:
       own=profile_by_color.get(standing['color'])
       if not own:continue
       context_key=config['board']+'|'+profile_group+'|'+own
       context=self.state.setdefault('context_stats',{}).setdefault(context_key,{'board':config['board'],'matchup':profile_group,'personality':own,'played':0,'wins':0,'points':0})
       context['played']+=1;context['points']+=standing['points']
       if winner and winner.color==standing['color']:context['wins']+=1
       for opponent in standings:
        other=profile_by_color.get(opponent['color'])
        if other and other!=own:
         key=own+'|'+other;self.state['head_to_head'][key]=self.state['head_to_head'].get(key,{'played':0,'wins':0})
         self.state['head_to_head'][key]['played']+=1
         if winner and winner.color==standing['color']:self.state['head_to_head'][key]['wins']+=1
    with self.lock:self.current_bridge=None
    if self.stop_event.is_set():break
  except Exception as exc:
   with self.lock:
    self.state['error']=f'{type(exc).__name__}: {exc}'
    self.state['status']='error'
    print(f"[Paint Arena] BATCH_ERROR {self.state['error']}",flush=True)
  finally:
   with self.lock:
    self.state['running']=False
    if self.stop_event.is_set():self.state['status']='stopped'
    elif self.state.get('error'):self.state['status']='error'
    else:self.state['status']='complete'
    self.state['finished_at']=datetime.datetime.now(datetime.timezone.utc).isoformat();self.current_bridge=None
 def stop(self):
  self.stop_event.set()
  with self.lock:
   bridge=self.current_bridge
   if bridge:
    with bridge.cv:bridge.generation+=1;bridge.cv.notify_all()
   if self.state.get('running'):self.state['status']='stopping'
  return True

BATCH=BatchSimulationManager()
CONTACT_RATE_LOCK=threading.Lock()
CONTACT_RATE_LIMIT={}

def supabase_contact_api(table, method='GET', query='', payload=None, prefer=None):
 url=(os.environ.get('SUPABASE_URL') or '').strip().rstrip('/')
 key=(os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or os.environ.get('SUPABASE_SECRET_KEY') or '').strip()
 if not url or not key:
  raise RuntimeError('Supabase is not configured.')
 endpoint=(url if url.endswith('/rest/v1') else url+'/rest/v1')+'/'+table
 if query:endpoint+='?'+query
 headers={'apikey':key,'Content-Type':'application/json'}
 if not key.startswith('sb_secret_'):headers['Authorization']='Bearer '+key
 if prefer:headers['Prefer']=prefer
 data=json.dumps(payload,default=str).encode('utf-8') if payload is not None else None
 request=urllib.request.Request(endpoint,data=data,headers=headers,method=method)
 with urllib.request.urlopen(request,timeout=15) as response:
  raw=response.read().decode('utf-8','replace')
  return json.loads(raw) if raw.strip() else None

def supabase_upsert_game(payload):
 url=(os.environ.get('SUPABASE_URL') or '').strip().rstrip('/')
 key=(os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or os.environ.get('SUPABASE_SECRET_KEY') or '').strip()
 if not url or not key:
  print('[Paint Arena] Supabase history not configured; set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in Render.',flush=True)
  return False
 endpoint=(url if url.endswith('/rest/v1') else url+'/rest/v1')+'/game_history'
 row={name:payload.get(name) for name in ('game_id','board','player_count','started_at','ended_at','duration_seconds','rounds_completed','status','winner','players','standings','events','final_board_state','phase_timings','decision_timings','card_plays','control_history')}
 row['game_data']=payload
 headers={'apikey':key,'Content-Type':'application/json','Prefer':'resolution=merge-duplicates,return=minimal'}
 # New Supabase sb_secret_* keys are opaque API keys, not JWTs; send them only via apikey.
 if not key.startswith('sb_secret_'):
  headers['Authorization']='Bearer '+key
 request=urllib.request.Request(endpoint,data=json.dumps(row,default=str).encode('utf-8'),headers=headers,method='POST')
 try:
  with urllib.request.urlopen(request,timeout=15) as response:
   print(f"[Paint Arena] SUPABASE_HISTORY status={response.status} game_id={payload.get('game_id')}",flush=True)
   return 200<=response.status<300
 except urllib.error.HTTPError as exc:
  try:
   detail=exc.read().decode('utf-8','replace')[:1200]
  except Exception:
   detail=''
  print(f"[Paint Arena] SUPABASE_HISTORY_ERROR game_id={payload.get('game_id')} status={exc.code} reason={exc.reason} response={detail}",flush=True)
  return False
 except Exception as exc:
  print(f"[Paint Arena] SUPABASE_HISTORY_ERROR game_id={payload.get('game_id')} error={type(exc).__name__}: {exc}",flush=True)
  return False

def save_configured_log(game,seed,path,board_name='unknown',game_id=None):
 started_at=B.game_started_at or datetime.datetime.now(datetime.timezone.utc).isoformat()
 ended_at=datetime.datetime.now(datetime.timezone.utc).isoformat() if game.game_over else None
 duration=round(time.perf_counter()-B.game_started_perf,4) if game.game_over and B.game_started_perf is not None else None
 players=[]
 for p in game.players:
  spec=next((x for x in (B.config or {}).get('players',[]) if str(x.get('color','')).lower()==p.color),{})
  final_control=spec.get('control','ai' if p.name in game.ai_profiles or p.name in getattr(game,'external_agent_names',set()) else 'human')
  initial_control=B.initial_player_controls.get(p.name,final_control)
  players.append({'name':p.name,'display_name':spec.get('player_name') or p.name,'color':p.color,'control':initial_control,'initial_control':initial_control,'final_control':final_control,'difficulty':str(spec.get('difficulty','')).lower() if final_control=='ai' else None,'profile':spec.get('profile') if final_control=='ai' else None})
 payload={'game_id':game_id,'board':board_name,'player_count':len(game.players),'created_at':started_at,'started_at':started_at,'ended_at':ended_at,'duration_seconds':duration,'seed':seed,'ai_version':'2.8','agent_versions':{game.agent_labels[name]:game.agent_versions.get(name,'submitted') for name in getattr(game,'external_agent_names',set())},'players':players,'player_order':[p.name for p in game.players],'round_orders':list(B.round_orders),'rounds_completed':game.round_index,'status':'complete' if game.game_over else 'in_progress','winner':(game.winner().name if game.game_over and game.winner() else ('TIE' if game.game_over else None)),'standings':[{'player':p.name,'color':p.color,'points':p.points,'energy':p.energy,'kill_track':p.kill_track,'respawn_track':p.respawn_track,'ability_track':p.ability_track,'breakdown':{'red':p.score_by_source.get('red_scoring_space',0),'green':p.score_by_source.get('green_scoring_space',0),'blue':p.score_by_source.get('blue_scoring_space',0),'energy':p.score_by_source.get('special_energy',0),'kill':p.score_by_source.get('special_kill',0)}} for p in game.standings()],'events':[{'phase':e.phase,'player':e.player,'detail':e.detail,'data':e.data} for e in game.events],'phase_timings':list(B.phase_timings),'decision_timings':list(B.decision_timings),'card_plays':list(B.card_plays),'control_history':list(B.control_history),'ai_planning_metrics':list(B.planning_metrics),'final_board_state':{'players':[{'player':p.name,'color':p.color,'energy':p.energy,'points':p.points,'units':[{'unit':u.number,'alive':u.alive,'position':list(u.position) if u.position is not None else None,'ability':u.ability} for u in p.units]} for p in game.players]}}
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(payload,indent=2,default=str),encoding='utf-8')
 if game.game_over: supabase_upsert_game(payload)
 return path

class Handler(BaseHTTPRequestHandler):
 def _seat_color(self,bridge,token):
  if not bridge.room_code:return None
  return next((color for color,value in bridge.seat_tokens.items() if value and secrets.compare_digest(value,str(token or ''))),None)
 def _json(self,obj,status=200):
  data=json.dumps(obj,default=str).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
 def do_GET(self):
  path=urlparse(self.path).path
  if path=='/':
   data=HTML.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
  elif path.startswith('/artwork/'):
   name=path.rsplit('/',1)[-1]
   allowed={'board1.webp','board2.webp'}
   if name not in allowed:self._json({'error':'Not found'},404)
   else:
    data=(HERE/'board_artwork'/name).read_bytes();self.send_response(200);self.send_header('Content-Type','image/webp');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','public, max-age=3600');self.end_headers();self.wfile.write(data)
  elif path.startswith('/setup-boards/'):
   name=path.rsplit('/',1)[-1]
   allowed={f'{b}.webp' for b in ('keep','bloom','whirl','tree','funnel','spark')}
   if name not in allowed:self._json({'error':'Not found'},404)
   else:
    data=(HERE/'game_assets'/'setup_boards'/name).read_bytes();self.send_response(200);self.send_header('Content-Type','image/webp');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','public, max-age=86400');self.end_headers();self.wfile.write(data)
  elif path.startswith('/assets/'):
   rel=path[len('/assets/'):]
   if '..' in rel or not rel.startswith(('team_logos/','team_banners/','unit_chits/','dice/','cards/','tiles/','bidboards/','planning_boards/','no_chits/','ui/')) and rel not in ('grenade_token.png','target_marker.png','Barrel.png','startplayer.webp'):
    self._json({'error':'Not found'},404)
   else:
    asset=HERE/'game_assets'/rel
    if not asset.is_file() or asset.suffix.lower() not in ('.png','.webp'):self._json({'error':'Not found'},404)
    else:
     data=asset.read_bytes();self.send_response(200);self.send_header('Content-Type','image/webp' if asset.suffix.lower()=='.webp' else 'image/png');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','public, max-age=3600');self.end_headers();self.wfile.write(data)
  elif path.startswith('/manual/'):
   name=path.rsplit('/',1)[-1]
   allowed={'BookCover.webp','BookBack.webp','BookPageCards.webp'}|{f'BookPage{i}.webp' for i in range(1,14)}
   if name not in allowed:self._json({'error':'Not found'},404)
   else:
    data=(HERE/'game_assets'/'manual'/name).read_bytes();self.send_response(200);self.send_header('Content-Type','image/webp');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','public, max-age=86400');self.end_headers();self.wfile.write(data)
  elif path=='/api/batch/status':
   self._json(BATCH.snapshot())
  elif path=='/api/history':
   base=(os.environ.get('SUPABASE_URL') or '').strip().rstrip('/')
   key=(os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or os.environ.get('SUPABASE_SECRET_KEY') or '').strip()
   if not base or not key:self._json({'error':'Game history is not configured on the server.'},503);return
   endpoint=(base if base.endswith('/rest/v1') else base+'/rest/v1')+'/game_history'
   query=parse_qs(urlparse(self.path).query)
   game_id=query.get('game_id',[''])[0]
   if game_id:
    params='select=*&game_id=eq.'+urllib.parse.quote(game_id,safe='')+'&limit=1'
   else:
    params='select=game_id,board,player_count,started_at,ended_at,inserted_at,duration_seconds,rounds_completed,status,winner,players,standings,phase_timings,decision_timings,card_plays&order=inserted_at.desc'
   headers={'apikey':key,'Accept':'application/json'}
   if not key.startswith('sb_secret_'):headers['Authorization']='Bearer '+key
   try:
    if game_id:
     req=urllib.request.Request(endpoint+'?'+params,headers=headers,method='GET')
     with urllib.request.urlopen(req,timeout=20) as response:rows=json.loads(response.read().decode('utf-8'))
     if rows:
      comments=supabase_contact_api('game_comments','GET','game_id=eq.'+urllib.parse.quote(game_id,safe='')+'&select=player_color,player_name,comment,created_at,updated_at&order=created_at.asc')
      rows[0]['comments']=comments or []
    else:
     board=(query.get('board',[''])[0] or '').lower()
     players_filter=query.get('players',[''])[0]
     mode=query.get('mode',[''])[0]
     difficulty=(query.get('difficulty',[''])[0] or '').lower()
     team_config=','.join(sorted(x for x in query.get('teams',[''])[0].lower().split(',') if x))
     date_from=query.get('from',[''])[0]
     date_to=query.get('to',[''])[0]
     # Push selective filters into PostgREST so Supabase does not return and
     # Python-filter the entire history table. Keep complex JSON-array filters local.
     db_filters=['status=eq.complete']
     if board:db_filters.append('board=eq.'+urllib.parse.quote(board,safe=''))
     if players_filter:db_filters.append('player_count=eq.'+urllib.parse.quote(players_filter,safe=''))
     if date_from:db_filters.append('started_at=gte.'+urllib.parse.quote(date_from+'T00:00:00',safe=':'))
     if date_to:db_filters.append('started_at=lte.'+urllib.parse.quote(date_to+'T23:59:59.999999',safe=':.'))
     base_query=endpoint+'?'+params+'&'+'&'.join(db_filters)
     rows=[];offset=0;page_size=100;target=250
     while len(rows)<target:
      req=urllib.request.Request(base_query+'&limit='+str(page_size)+'&offset='+str(offset),headers={**headers,'Prefer':'count=none'},method='GET')
      with urllib.request.urlopen(req,timeout=25) as response:page=json.loads(response.read().decode('utf-8'))
      if not page:break
      offset+=len(page)
      for g in page:
       date=str(g.get('started_at') or g.get('inserted_at') or g.get('ended_at') or '')[:10]
       if date_from and (not date or date<date_from):continue
       if date_to and (not date or date>date_to):continue
       ps=g.get('players') or []
       ai=[p for p in ps if str(p.get('initial_control') or p.get('control') or '').lower()=='ai']
       humans=[p for p in ps if str(p.get('initial_control') or p.get('control') or '').lower()=='human']
       game_mode='ai_only' if ai and not humans else ('some_ai' if ai and humans else 'no_ai')
       if mode and game_mode!=mode:continue
       if team_config and ','.join(sorted(str(p.get('color','')).lower() for p in ps))!=team_config:continue
       if difficulty and not any(str(p.get('difficulty') or '').lower()==difficulty for p in ai):continue
       rows.append(g)
       if len(rows)>=target:break
      if len(page)<page_size:break
    self._json({'games':rows})
   except urllib.error.HTTPError as exc:self._json({'error':'Supabase history query failed.','detail':exc.read().decode('utf-8','replace')[:1000]},502)
   except Exception as exc:self._json({'error':str(exc)},502)
  elif path=='/api/room':
   code=parse_qs(urlparse(self.path).query).get('code',[''])[0].strip().upper()
   game_id=B._rooms.get(code);bridge=B.get_session(game_id) if game_id else None
   if bridge is None:self._json({'error':'Room not found.'},404)
   else:
    B.touch(game_id)
    with bridge.cv:
     available=[{'color':c,'label':{'blue':'Blue','red':'Red','yellow':'Tan','green':'Green','orange':'Brown','white':'White'}.get(c,c.title())} for c,token in bridge.seat_tokens.items() if token is None]
    self._json({'available_teams':available})
  elif path=='/api/state':
   query=parse_qs(urlparse(self.path).query);game_id=query.get('game_id',[''])[0];token=query.get('seat_token',[''])[0]
   try:
    bridge=B.get_session(game_id);B.bind(bridge);snap=B.snapshot()
    snap['board_name']=(bridge.config or {}).get('board','bloom')
    snap['is_host']=not bool(bridge.room_code) or bool(bridge.host_token and secrets.compare_digest(bridge.host_token,token))
    if bridge.room_code:
     color=self._seat_color(bridge,token)
     if color is None:self._json({'error':'Join this room with its code and a human team before viewing the game.'},403);return
     snap['room_code']=bridge.room_code;snap['seat_color']=color
     with bridge.cv: bridge.seat_last_seen[color]=time.monotonic();last_seen=dict(bridge.seat_last_seen)
     now=time.monotonic()
     for player_row in snap.get('players',[]):
      player_spec=next((x for x in (bridge.config or {}).get('players',[]) if str(x.get('color','')).lower()==player_row.get('color')),{})
      if player_spec.get('control') in ('human','ai'): player_row['control_changeable']=True
      if player_spec.get('control')=='human':
       player_row['human']=True
       seen=last_seen.get(player_row.get('color'),0)
       player_row['connected']=bool(seen and now-seen<20)
     own_player=next((p for p in (bridge.game.players if bridge.game else []) if p.color==color),None)
     snap['plan_display']=bridge.plan_displays.get(own_player.name) if own_player else None
     if snap.get('phase')=='PLANNING' and bridge.plan_requests:
      own_player=next((p for p in (bridge.game.players if bridge.game else []) if p.color==color),None)
      own_plan=bridge.plan_requests.get(own_player.name) if own_player else None
      if own_plan and own_player.name not in bridge.plan_answers:snap['prompt']=dict(own_plan)
      elif own_plan:snap['prompt']={'kind':'plan_wait','title':'Plan submitted','data':{'message':'Your plan is locked in. Waiting for the other human players.'}}
      else:snap['prompt']={'kind':'plan_wait','title':'Waiting for other players','data':{'message':'The other human players are still planning.'}}
     prompt=snap.get('prompt')
     if prompt:snap['prompt']=dict(prompt)
     if prompt and prompt.get('owner') and prompt.get('kind')!='plan':
      owner_color=next((p.color for p in (bridge.game.players if bridge.game else []) if p.name==prompt['owner']),None)
      if owner_color!=color:snap['prompt']=None
     if snap.get('prompt'):snap['prompt'].pop('owner',None)
    self._json(snap)
   except KeyError as exc:self._json({'error':str(exc)},404)
  elif path=='/api/artwork-geometry':
   query=parse_qs(urlparse(self.path).query)
   board=(query.get('board',[''])[0] or '').lower()
   try:
    from paint_arena_artwork_geometry import load_artwork_wall_geometry
    width=int(query.get('width',['5400'])[0]);height=int(query.get('height',['5400'])[0])
    self._json(load_artwork_wall_geometry(board,width,height))
   except KeyError as exc:self._json({'error':str(exc)},404)
   except (TypeError,ValueError) as exc:self._json({'error':str(exc)},400)
  elif path=='/api/board-preview':
   board=urlparse(self.path).query.split('board=',1)[-1].split('&',1)[0].lower(); files={'keep':'keep_board_setup_v14.json','bloom':'bloom_board_setup_v1.json','whirl':'whirl_board_setup_v1.json','tree':'tree_board_setup_v1.json','funnel':'funnel_board_setup_v1.json','spark':'spark_board_setup_v1.json'}; fn=files.get(board)
   if not fn:self._json({'error':'Unknown board'},400)
   else:
    d=json.loads((HERE/fn).read_text(encoding='utf-8'))
    self._json({'cells':d.get('cells',[]),'starting_spaces':d.get('starting_spaces',{}),'scoring_spaces':d.get('scoring_spaces',{}),'barrels':d.get('barrels',[]),'walls':d.get('walls',[]),'perimeter_walls':d.get('perimeter_walls',[]),'symmetry':d.get('symmetry'),'geometry_integration':d.get('geometry_integration',{'status':'canonical_gameplay_coordinates','transform':'none'})})
  else:self._json({'error':'Not found'},404)
 def do_POST(self):
  try:
   n=int(self.headers.get('Content-Length','0'))
   payload=json.loads(self.rfile.read(n) or b'{}')
   route=urlparse(self.path).path
   query=parse_qs(urlparse(self.path).query)
   if route=='/api/contact':
    name=str(payload.get('name','')).strip()
    email=str(payload.get('email','')).strip()
    message=str(payload.get('message','')).strip()
    if payload.get('website'):
     self._json({'ok':True});return
    if not name or len(name)>80 or len(email)>254 or not message or len(message)>5000 or any(ord(c)<32 and c not in '\r\n\t' for c in name+email+message):
     self._json({'error':'Please provide a valid name and message (maximum 5,000 characters).'},400);return
    if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email):
     self._json({'error':'Please enter a valid email address or leave it blank.'},400);return
    client_ip=self.client_address[0]
    now=time.time()
    with CONTACT_RATE_LOCK:
     recent=[stamp for stamp in CONTACT_RATE_LIMIT.get(client_ip,[]) if now-stamp<3600]
     if len(recent)>=5:
      CONTACT_RATE_LIMIT[client_ip]=recent
      self._json({'error':'Please wait before sending another message.'},429);return
     recent.append(now);CONTACT_RATE_LIMIT[client_ip]=recent
    api_key=(os.environ.get('RESEND_API_KEY') or '').strip()
    sender=(os.environ.get('CONTACT_FROM') or '').strip()
    if not api_key or not sender:
     self._json({'error':'Contact email is not configured yet. Please try again later.'},503);return
    try:
     settings_rows=supabase_contact_api('contact_settings','GET','id=eq.1&select=recipient_email,subject,enabled')
     settings=settings_rows[0] if settings_rows else None
     if not settings or not settings.get('enabled',True):
      self._json({'error':'Contact email is temporarily unavailable. Please try again later.'},503);return
     recipient=str(settings.get('recipient_email') or '').strip()
     subject=str(settings.get('subject') or '').strip()
     if not recipient or not subject or len(recipient)>254 or len(subject)>200:
      raise RuntimeError('Contact settings are incomplete or invalid.')
     row={'name':name,'reply_to':email or None,'message':message,'recipient_email':recipient,'subject':subject,'sender_email':sender,'status':'pending'}
     saved=supabase_contact_api('contact_messages','POST','',row,'return=representation')
     if not saved or not saved[0].get('id'):
      raise RuntimeError('Contact message could not be recorded.')
     message_id=saved[0]['id']
    except Exception as exc:
     print(f'[Paint Arena] CONTACT_DATABASE_ERROR {type(exc).__name__}: {exc}',flush=True)
     self._json({'error':'The contact service is temporarily unavailable. Please try again later.'},503);return
    body_text=f"New Paint Arena contact message\n\nFrom: {name}"+(f"\nReply-to: {email}" if email else '')+f"\n\n{message}"
    mail_payload={'from':sender,'to':[recipient],'subject':subject,'text':body_text}
    if email:mail_payload['reply_to']=email
    request=urllib.request.Request('https://api.resend.com/emails',data=json.dumps(mail_payload).encode('utf-8'),headers={'Authorization':'Bearer '+api_key,'Content-Type':'application/json','Accept':'application/json','User-Agent':'PaintArena/1.0 (contact form)'},method='POST')
    try:
     with urllib.request.urlopen(request,timeout=15) as response:
      result=json.loads(response.read().decode('utf-8','replace') or '{}')
      resend_id=result.get('id')
      try:
       supabase_contact_api('contact_messages','PATCH','id=eq.'+urllib.parse.quote(str(message_id),safe=''),{'status':'sent','resend_id':resend_id,'sent_at':datetime.datetime.now(datetime.timezone.utc).isoformat()})
      except Exception as db_exc:
       print(f'[Paint Arena] CONTACT_STATUS_UPDATE_ERROR {type(db_exc).__name__}: {db_exc}',flush=True)
      print(f'[Paint Arena] CONTACT_EMAIL status={response.status} message_id={message_id} resend_id={resend_id}',flush=True)
      self._json({'ok':True});return
    except urllib.error.HTTPError as exc:
     detail=exc.read().decode('utf-8','replace')[:500]
     try:supabase_contact_api('contact_messages','PATCH','id=eq.'+urllib.parse.quote(str(message_id),safe=''),{'status':'failed','error_detail':detail})
     except Exception as db_exc:print(f'[Paint Arena] CONTACT_STATUS_UPDATE_ERROR {type(db_exc).__name__}: {db_exc}',flush=True)
     print(f'[Paint Arena] CONTACT_EMAIL_ERROR status={exc.code} response={detail}',flush=True)
     self._json({'error':'The email service could not send your message. Please try again later.'},502);return
    except Exception as exc:
     try:supabase_contact_api('contact_messages','PATCH','id=eq.'+urllib.parse.quote(str(message_id),safe=''),{'status':'failed','error_detail':f'{type(exc).__name__}: {exc}'[:500]})
     except Exception as db_exc:print(f'[Paint Arena] CONTACT_STATUS_UPDATE_ERROR {type(db_exc).__name__}: {db_exc}',flush=True)
     print(f'[Paint Arena] CONTACT_EMAIL_ERROR {type(exc).__name__}: {exc}',flush=True)
     self._json({'error':'The email service is temporarily unavailable. Please try again later.'},502);return
   if route=='/api/batch/start':
    ok,message=BATCH.start(payload);self._json({'ok':ok,'message':message},200 if ok else 400);return
   if route=='/api/batch/stop':
    BATCH.stop();self._json({'ok':True});return
   if route=='/api/start':
    game_id,bridge=B.create_session();B.bind(bridge)
    with B.cv:
     specs=payload.get('players',[])
     if len(specs) not in (2,3,4,5,6):
      B.remove_session(game_id);self._json({'error':'Choose between 2 and 6 players.'},400)
      return
     board_name=payload.get('board','keep').lower()
     if board_name not in ('keep','bloom','whirl','tree','funnel','spark'):
      B.remove_session(game_id);self._json({'error':'Choose Keep, Bloom, Whirl, Tree, Funnel, or Spark.'},400)
      return
     if len({x.get('color') for x in specs})!=len(specs) or any(
      x.get('control') not in ('human','ai') or x.get('color') not in ('blue','red','yellow','green','orange','white') or
      (x.get('control')=='ai' and (str(x.get('difficulty','easy')).lower() not in ('easy','medium','hard') or (x.get('profile','').lower()!='random' and x.get('profile','').lower() not in (set(HARD_PERSONALITY_LABELS) if str(x.get('difficulty','easy')).lower()=='hard' else (set(LEDGER_PERSONALITY_LABELS) if str(x.get('difficulty','easy')).lower()=='medium' else set(h.PROFILES))))))
      for x in specs):
      B.remove_session(game_id);self._json({'error':'Invalid player configuration. Check each AI team’s difficulty and personality.'},400)
      return
     B.generation+=1
     generation=B.generation
     B.started=True
     B.worker_active=True
     B.finished=False
     B.error=None
     B.game=None
     B.planning_positions=None
     B.prompt=None
     B.answer=None
     B.visual=None
     B.execution_card=None
     B.plan_display=None
     B.plan_displays.clear()
     B.current_action_player=None
     B.current_bidder=None
     B.planning_metrics=[]
     B.planning_round_started=None
     B.stage='STARTING_WORKER'
     B.seed=int(payload.get('seed',20261204))
     B.auto_execute=bool(payload.get('auto_execute',True))
     B.config={'players':specs,'board':board_name,'faster_movement':bool(payload.get('faster_movement',False))}
     worker_config=dict(B.config);worker_seed=B.seed
    try:
     worker=threading.Thread(target=game_worker,args=(worker_config,worker_seed,generation,bridge),daemon=True,name='PaintArenaGameWorker')
     worker.game_generation=generation
     worker.start()
    except Exception as e:
     with B.cv:
      if generation==B.generation:
       B.started=False
       B.worker_active=False
       B.stage='ERROR'
       B.error=f'Could not start game worker: {e}'
      B.finished=True
      B.cv.notify_all()
     B.remove_session(game_id);self._json({'error':B.error},500)
     return
    human_colors=[str(x['color']).lower() for x in specs if x.get('control')=='human']
    if len(human_colors)>1:
     room_code,host_color,host_token=B.create_room(game_id,bridge,human_colors)
    else:
     room_code=None;host_color=human_colors[0] if human_colors else None;host_token=None
    self._json({'ok':True,'game_id':game_id,'room_code':room_code,'seat_color':host_color,'seat_token':host_token})
    return
   if route=='/api/join':
    code=str(payload.get('room_code','')).strip().upper();color=str(payload.get('color','')).strip().lower();player_name=str(payload.get('player_name','')).strip()[:24]
    if not player_name:self._json({'error':'Enter your name.'},400);return
    try:
     game_id,token=B.join_room(code,color)
     bridge=B.get_session(game_id)
     with bridge.cv:
      for spec in (bridge.config or {}).get('players',[]):
       if str(spec.get('color','')).lower()==color:spec['player_name']=player_name
     self._json({'ok':True,'game_id':game_id,'seat_token':token,'seat_color':color})
    except KeyError as exc:self._json({'error':str(exc)},404)
    except ValueError as exc:self._json({'error':str(exc)},409)
    return
   if route=='/api/control':
    game_id=query.get('game_id',[''])[0]
    try:bridge=B.get_session(game_id)
    except KeyError as exc:self._json({'error':str(exc)},404);return
    token=query.get('seat_token',[''])[0]
    if not bridge.room_code or not bridge.host_token or not secrets.compare_digest(bridge.host_token,token):
     self._json({'error':'Only the host can change team control.'},403);return
    color=str(payload.get('color','')).lower();control=str(payload.get('control','')).lower()
    with bridge.cv:
     spec=next((x for x in (bridge.config or {}).get('players',[]) if str(x.get('color','')).lower()==color),None)
     player=next((p for p in (bridge.game.players if bridge.game else []) if p.color==color),None)
     if not spec or not player or spec.get('control') not in ('human','ai'):
      self._json({'error':'That team cannot be changed.'},400);return
     if control not in ('human','ai') or spec.get('control')==control:
      self._json({'error':'Choose the other control mode.'},400);return
     if control=='ai':
      seen=bridge.seat_last_seen.get(color,0)
      if seen and time.monotonic()-seen<20:
       self._json({'error':'That player is still online. Wait until the connection is marked Offline.'},409);return
     pending_bid=bool(control=='ai' and bridge.current_bidder==player.name and bridge.prompt and bridge.prompt.get('kind')=='bid' and bridge.prompt.get('owner')==player.name)
     pending_prompt=bool(control=='ai' and bridge.prompt and bridge.prompt.get('owner')==player.name)
     pending_plan=bool(control=='ai' and player.name in bridge.plan_requests and player.name not in bridge.plan_answers)
     if (bridge.game and bridge.game.phase=='PLANNING' and not pending_plan) or (bridge.prompt and bridge.prompt.get('owner')==player.name and not pending_prompt) or (player.name in bridge.plan_requests and not pending_plan) or (bridge.current_action_player==player.name and not pending_prompt) or (bridge.current_bidder==player.name and not pending_bid):
      self._json({'error':'That team is not waiting for a decision that can be transferred safely. Try again when its prompt is active.'},409);return
     if not bridge.control_update:
      self._json({'error':'The game worker is not ready for control changes yet.'},409);return
     try:bridge.control_update(player.name,control)
     except Exception as exc:self._json({'error':str(exc)},400);return
     if pending_bid or pending_prompt: bridge.answer={'_takeover':True}
     if pending_plan: bridge.plan_answers[player.name]={'_takeover':True}
     bridge.cv.notify_all()
    B.touch(game_id);self._json({'ok':True,'control':control});return
   if route=='/api/name':
    game_id=query.get('game_id',[''])[0]
    try:bridge=B.get_session(game_id)
    except KeyError as exc:self._json({'error':str(exc)},404);return
    if not bridge.room_code or self._seat_color(bridge,query.get('seat_token',[''])[0]) is None:self._json({'error':'Invalid host session.'},403);return
    player_name=str(payload.get('player_name','')).strip()[:24]
    if not player_name:self._json({'error':'Enter your name.'},400);return
    with bridge.cv:
     host_color=next((c for c,t in bridge.seat_tokens.items() if t and secrets.compare_digest(t,query.get('seat_token',[''])[0])),None)
     for spec in (bridge.config or {}).get('players',[]):
      if str(spec.get('color','')).lower()==host_color:spec['player_name']=player_name
    B.touch(game_id);self._json({'ok':True});return
   if route=='/api/activity':
    game_id=query.get('game_id',[''])[0]
    try:bridge=B.get_session(game_id)
    except KeyError as exc:self._json({'error':str(exc)},404);return
    if bridge.room_code and self._seat_color(bridge,query.get('seat_token',[''])[0]) is None:
     self._json({'error':'Invalid room seat token.'},403);return
    B.touch(game_id);self._json({'ok':True});return
   if route=='/api/reset':
    game_id=query.get('game_id',[''])[0]
    try:B.bind(B.get_session(game_id))
    except KeyError as exc:self._json({'error':str(exc)},404);return
    B.touch(game_id)
    with B.cv:
     B.generation+=1
     B.prompt=None
     B.answer=None
     B.plan_requests.clear();B.plan_answers.clear()
     B.game=None
     B.planning_positions=None
     B.plan_display=None
     B.plan_displays.clear()
     B.error=None
     B.finished=False
     B.seed=20261204
     B.log_path=None
     B.config=None
     B.started=False
     B.auto_execute=True
     B.visual=None
     B.execution_card=None
     B.current_action_player=None
     B.current_bidder=None
     B.stage='IDLE'
     B.worker_active=False
     B.cv.notify_all()
    if game_id:B.remove_session(game_id)
    self._json({'ok':True})
    return
   if route=='/api/history/comment':
    game_id=str(query.get('game_id',[''])[0] or '').strip()
    color=str(payload.get('player_color','')).strip().lower()
    comment=str(payload.get('comment',''))
    if not game_id or color not in ('blue','red','yellow','green','orange','white') or len(comment)>2000:
     self._json({'error':'Invalid game, player, or comment (maximum 2,000 characters).'},400);return
    try:bridge=B.get_session(game_id)
    except KeyError:
     self._json({'error':'Comments can only be added while this game session is still available.'},410);return
    player=next((p for p in (bridge.game.players if bridge.game else []) if p.color==color),None)
    if not player:
     self._json({'error':'Player not found in this game.'},404);return
    if bridge.room_code:
     authorized=self._seat_color(bridge,query.get('seat_token',[''])[0])==color
    else:
     initial=bridge.initial_player_controls.get(player.name,'human')
     current_control=next((x.get('control','human') for x in (bridge.config or {}).get('players',[]) if str(x.get('color','')).lower()==color),'human')
     authorized=(initial=='human' and str(current_control).lower()=='human')
    if not authorized:
     self._json({'error':'You can only edit the comment for your own human team.'},403);return
    player_name=next((str(x.get('player_name') or '').strip() for x in (bridge.config or {}).get('players',[]) if str(x.get('color','')).lower()==color and x.get('player_name')),player.name)
    try:
     filter_query='game_id=eq.'+urllib.parse.quote(game_id,safe='')+'&player_color=eq.'+urllib.parse.quote(color,safe='')
     if not comment.strip():
      supabase_contact_api('game_comments','DELETE',filter_query)
      saved=None
     else:
      saved=supabase_contact_api('game_comments','POST','on_conflict=game_id,player_color',{'game_id':game_id,'player_color':color,'player_name':player_name,'comment':comment.strip(),'updated_at':datetime.datetime.now(datetime.timezone.utc).isoformat()},'resolution=merge-duplicates,return=representation')
     self._json({'ok':True,'comment':saved[0] if saved else None});return
    except Exception as exc:
     print(f'[Paint Arena] GAME_COMMENT_ERROR game_id={game_id} color={color} {type(exc).__name__}: {exc}',flush=True)
     self._json({'error':'The comment could not be saved. Please try again.'},503);return
   if route!='/api/answer':
    self._json({'error':'Not found'},404)
    return
   game_id=query.get('game_id',[''])[0]
   try:B.bind(B.get_session(game_id))
   except KeyError as exc:self._json({'error':str(exc)},404);return
   B.touch(game_id)
   color=None
   if B.room_code:
    color=self._seat_color(B,query.get('seat_token',[''])[0])
    if color is None:self._json({'error':'Invalid room seat token.'},403);return
   if B.plan_requests:
    if B.room_code:
     player=next((p for p in (B.game.players if B.game else []) if p.color==color),None)
     plan_owner=player.name if player and player.name in B.plan_requests else None
    else:
     plan_owner=next(iter(B.plan_requests)) if len(B.plan_requests)==1 else None
    if plan_owner:
     ok,msg=B.submit_plan(plan_owner,payload);self._json({'ok':ok,'message':msg},200 if ok else 409);return
   if B.room_code:
    prompt=B.prompt
    if prompt and prompt.get('owner'):
     owner_color=next((p.color for p in (B.game.players if B.game else []) if p.name==prompt['owner']),None)
     if owner_color!=color:self._json({'error':'It is not your team decision.'},403);return
   ok,msg=B.submit(payload)
   self._json({'ok':ok,'message':msg},200 if ok else 409)
  except Exception as e:
   self._json({'error':str(e)},400)
 def log_message(self,*args):pass

def _cleanup_loop():
 while True:
  try:B.cleanup_expired(3600)
  except Exception as exc:print(f'[Paint Arena] CLEANUP_ERROR {type(exc).__name__}: {exc}',flush=True)
  time.sleep(60)

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--port',type=int,default=int(os.environ.get('PORT','8765')));args=ap.parse_args()
 try:
  server=ThreadingHTTPServer(('0.0.0.0',args.port),Handler)
 except OSError as e:
  print(f'ERROR: Could not start the Paint Arena server on port {args.port}: {e}',flush=True)
  print('Another Paint Arena instance may already be running. Close it or start with a different --port.',flush=True)
  raise
 url=f'http://127.0.0.1:{args.port}/'
 print(f'Paint Arena UI is ready at {url}',flush=True)
 print('Choose board, optional variant, active team seats, per-team difficulty, controllers, and AI personalities in your browser.',flush=True)
 print('Keep this window open while playing. Press Ctrl+C to stop.',flush=True)
 # Open only after the HTTP server has successfully bound its port.
 try:
  webbrowser.open(url)
 except Exception as e:
  print(f'Browser could not be opened automatically: {e}',flush=True)
 cleanup_thread=threading.Thread(target=_cleanup_loop,daemon=True,name='PaintArenaSessionCleanup')
 cleanup_thread.start()
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close()
if __name__=='__main__':main()