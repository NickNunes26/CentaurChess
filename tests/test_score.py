import pytest
from src.schema.score import MATE_CP, format_eval, to_cp


def test_mate_scores_are_not_equal_positions():
    assert to_cp(None, 1) == MATE_CP - 1
    assert to_cp(None, -2) == -MATE_CP + 2
    assert to_cp(None, 0) == -MATE_CP  # side to move is checkmated


def test_faster_mate_is_better():
    assert to_cp(None, 1) > to_cp(None, 5) > to_cp(900, None)


def test_missing_score_is_an_error():
    with pytest.raises(ValueError):
        to_cp(None, None)


def test_formatting():
    assert format_eval(125) == "+1.25"
    assert format_eval(to_cp(None, 3)) == "#+3"
    assert format_eval(-to_cp(None, 3)) == "#-3"
    assert format_eval(-to_cp(None, 0)) == "#+"
