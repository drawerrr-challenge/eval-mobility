from __future__ import annotations

from pathlib import Path

from drawerrr_eval.case_loader import load_cases
from drawerrr_eval.outcomes.base import Outcome, OutcomeCase


def load_all_category_cases(base: Path, outcome: Outcome) -> list[OutcomeCase]:
    merged: list[OutcomeCase] = []
    for case_file in sorted(base.rglob("cases.jsonl")):
        cases, _, _ = load_cases(case_file.parent, outcome)
        merged.extend(cases)
    if not merged:
        raise FileNotFoundError(f"No cases.jsonl under {base}")
    return merged