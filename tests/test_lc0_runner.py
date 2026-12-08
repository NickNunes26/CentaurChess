import chess
from src.maia.lc0_runner import _POLICY_LINE_RE

# Real sample lines captured from `lc0.exe --weights=maia-1500.pb.gz` with
# VerboseMoveStats enabled, running `go nodes 1` on the starting position.
SAMPLE_LINES = [
    "info string b1a3  (34  ) N:       0 (+ 0) (P:  0.04%) (WL:  -.-----) (D: -.---) (M:  -.-) (Q:  0.04017) (U: 0.00075) (S:  0.04092) (V:  -.----) ",
    "info string g1f3  (159 ) N:       0 (+ 0) (P:  4.35%) (WL:  -.-----) (D: -.---) (M:  -.-) (Q:  0.04017) (U: 0.07597) (S:  0.11614) (V:  -.----) ",
    "info string e2e4  (322 ) N:       0 (+ 0) (P: 50.22%) (WL:  -.-----) (D: -.---) (M:  -.-) (Q:  0.04017) (U: 0.87639) (S:  0.91655) (V:  -.----) ",
    "info string node  (  20) N:       1 (+ 0) (P:  0.00%) (WL:  0.03821) (D: 0.038) (M:  0.0) (Q:  0.03821) (V:  0.0402) ",
    "bestmove e2e4",
]

def test_policy_line_regex_extracts_move_and_probability():
    matches = [(m.group(1), float(m.group(2))) for line in SAMPLE_LINES if (m := _POLICY_LINE_RE.match(line))]
    assert ("e2e4", 50.22) in matches
    assert ("g1f3", 4.35) in matches
    assert ("b1a3", 0.04) in matches

def test_full_parse_pipeline_filters_the_non_move_node_summary_line():
    # Mirrors Lc0Runner.get_move_policy's parsing loop: the "node" summary line
    # matches the regex shape but isn't a real move, and must be dropped because
    # chess.Move.from_uci("node") fails / isn't a legal move on the board.
    board = chess.Board()  # starting position, matches the sample lines above
    policy = {}
    for line in SAMPLE_LINES:
        match = _POLICY_LINE_RE.match(line)
        if not match:
            continue
        move_uci, prob_pct = match.group(1), match.group(2)
        try:
            move = chess.Move.from_uci(move_uci)
        except Exception:
            continue
        if not board.is_legal(move):
            continue
        policy[move_uci] = float(prob_pct) / 100.0

    assert "node" not in policy
    assert policy["e2e4"] == 0.5022
    assert policy["g1f3"] == 0.0435
