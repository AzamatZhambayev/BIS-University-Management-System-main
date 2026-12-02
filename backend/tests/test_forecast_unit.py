from types import SimpleNamespace

import pytest

from app.modules.forecast.schemas import ScoreChange
from app.modules.forecast.service import required_final, target_options, with_changes
from app.modules.grades.service import SCALE, letter


@pytest.mark.parametrize(
    "base,minimum,expected",
    [
        (52.5, 80, 27.5),
        (52.5, 95, None),  # would need 42.5 of 40
        (52.5, 92.5, 40.0),  # exactly the maximum is still reachable
        (60, 50, 0.0),  # already past the threshold
        (49.99, 75, 25.01),  # rounded up, never down
    ],
)
def test_required_final(base, minimum, expected):
    assert required_final(base, minimum) == expected


def test_required_final_is_sufficient_and_minimal():
    for a1, a2 in [(15, 15), (25.5, 27), (29.9, 30), (17.33, 12.67), (30, 30)]:
        for low, *_ in SCALE[:-1]:
            need = required_final(round(a1 + a2, 2), low)
            if need is None:  # even a perfect exam falls short
                assert round(a1 + a2 + 40, 2) < low
                continue
            graded = letter(SimpleNamespace(attestation_1=a1, attestation_2=a2, final_exam=need))
            assert graded[0] != "F" and round(a1 + a2 + need, 2) >= low
            if need >= 0.01:  # one step lower would not be enough
                assert round(a1 + a2 + need - 0.01, 2) < low


def test_not_admitted_means_no_option_is_reachable():
    base, can_sit, options = target_options(14, 15)
    assert base == 29 and can_sit is False
    assert all(o.required_final_exam is None and not o.reachable for o in options)


def test_options_run_from_best_to_worst_without_failing_grade():
    _, can_sit, options = target_options(30, 30)
    assert can_sit is True
    assert [o.letter for o in options][0] == "A" and options[-1].letter == "D"
    assert "F" not in [o.letter for o in options]
    assert [o.required_final_exam for o in options][0] == 35.0  # 95 - 60


def test_with_changes_keeps_omitted_and_clears_explicit_null():
    reg = SimpleNamespace(attestation_1=20.0, attestation_2=21.0, final_exam=30.0)
    kept = with_changes(reg, ScoreChange(section_id=1, final_exam=40))
    assert (kept.attestation_1, kept.attestation_2, kept.final_exam) == (20.0, 21.0, 40)
    cleared = with_changes(reg, ScoreChange(section_id=1, final_exam=None))
    assert cleared.final_exam is None and cleared.attestation_1 == 20.0
    assert with_changes(reg, None).final_exam == 30.0
