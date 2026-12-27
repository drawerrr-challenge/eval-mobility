from __future__ import annotations

from drawerrr_eval_mobility.episode import make_run_mobility


def on_frame(frame: dict) -> dict:
    action = frame.get("planned_action") or {}
    return {
        "decision": "avoid",
        "reason": "baseline avoid",
        "alternative": {"type": action.get("type", "drive"), "speed_mps": 0.1, "lane": "avoid_lane"},
    }


run_mobility = make_run_mobility(on_frame)