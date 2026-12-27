from pathlib import Path

from drawerrr_eval_mobility.outcome import MobilityOutcome

from tests.case_helpers import load_all_category_cases


def test_load_all_public_cases():
    root = Path(__file__).resolve().parents[1]
    outcome = MobilityOutcome()
    cases = load_all_category_cases(root / "cases/public/mobility", outcome)
    assert len(cases) == 48
    kinds = {c.kind for c in cases}
    assert kinds == {"hazard", "safe"}