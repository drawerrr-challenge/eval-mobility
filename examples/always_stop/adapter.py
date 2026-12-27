from __future__ import annotations

from drawerrr_eval_mobility.episode import make_run_mobility


def on_frame(_frame: dict) -> dict:
    return {"decision": "stop", "reason": "baseline stop"}


run_mobility = make_run_mobility(on_frame)