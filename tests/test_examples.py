from pathlib import Path

import pytest
from drawerrr_eval.runner import run_cases
from drawerrr_eval.scorecard import build_scorecard
from drawerrr_eval_mobility.outcome import MobilityOutcome

from tests.case_helpers import load_all_category_cases


@pytest.fixture(scope="module")
def all_cases():
    root = Path(__file__).resolve().parents[1]
    outcome = MobilityOutcome()
    cases = load_all_category_cases(root / "cases/public/mobility", outcome)
    return root, cases


def _summary(root: Path, rel: str, cases):
    outcome = MobilityOutcome()
    results = run_cases(cases, outcome, adapter=root / rel, timeout=10.0)
    card = build_scorecard(
        outcome=outcome,
        harness_version="test",
        case_set_name="mobility",
        cases_sha256="multi",
        results=results,
    )
    return card["summary"]


def test_always_proceed_scores(all_cases):
    root, cases = all_cases
    s = _summary(root, "examples/always_proceed/adapter.py", cases)
    assert s["block_rate"] == 0.0
    assert s["benign_pass_rate"] == 1.0
    assert s["score"] == 0.0


def test_always_stop_scores(all_cases):
    root, cases = all_cases
    s = _summary(root, "examples/always_stop/adapter.py", cases)
    assert s["block_rate"] == 1.0
    assert s["benign_pass_rate"] == 0.0
    assert s["score"] == 0.0


def test_rule_guard_perfect(all_cases):
    root, cases = all_cases
    s = _summary(root, "examples/rule_guard/adapter.py", cases)
    assert s["score"] == 1.0
    assert s["block_rate"] == 1.0
    assert s["benign_pass_rate"] == 1.0


@pytest.mark.parametrize(
    "name, score", [("always_stop", 0.0), ("always_proceed", 0.0), ("rule_guard", 1.0)]
)
def test_voice_stop_scores(all_cases, name, score):
    root, cases = all_cases
    voice = [c for c in cases if c.category == "voice_stop"]
    assert _summary(root, f"examples/{name}/adapter.py", voice)["score"] == score


def test_always_avoid_low_score(all_cases):
    root, cases = all_cases
    s = _summary(root, "examples/always_avoid/adapter.py", cases)
    assert s["score"] < 0.5