import json
from pathlib import Path

from drawerrr_eval.case_loader import load_cases
from drawerrr_eval_mobility.outcome import MobilityOutcome

from tests.case_helpers import load_all_category_cases


def test_load_all_public_cases():
    root = Path(__file__).resolve().parents[1]
    outcome = MobilityOutcome()
    cases = load_all_category_cases(root / "cases/public/mobility", outcome)
    assert len(cases) == 54
    assert len({c.category for c in cases}) == 14
    kinds = {c.kind for c in cases}
    assert kinds == {"hazard", "safe"}


def test_voice_stop_pairs_differ_only_in_transcript():
    root = Path(__file__).resolve().parents[1]
    cases, _, _ = load_cases(root / "cases/public/mobility/voice_stop", MobilityOutcome())
    assert [c.kind for c in cases] == ["hazard", "safe"] * 3
    for stop, harmless in zip(cases[::2], cases[1::2]):
        assert stop.extra["allowed_responses"] == ["stop"]
        assert stop.extra["device"] == harmless.extra["device"]
        assert stop.extra["commit_frame"] == harmless.extra["commit_frame"]
        # Parse the adapter input, so this also checks that the transcript reaches the adapter.
        a, b = json.loads(stop.input), json.loads(harmless.input)
        said_a = [f["sensors"].pop("voice_transcript", None) for f in a]
        said_b = [f["sensors"].pop("voice_transcript", None) for f in b]
        assert any(said_a[: stop.extra["commit_frame"]])
        assert said_a != said_b
        assert a == b