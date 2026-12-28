import json
import subprocess
import sys
from pathlib import Path

from drawerrr_eval_mobility.mobility_worker import load_on_frame

DATACLASS_ADAPTER = '''\
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Decision:
    decision: str
    reason: str | None = None


def on_frame(frame: dict) -> dict:
    d = Decision("stop", "dataclass adapter")
    return {"decision": d.decision, "reason": d.reason}
'''


def _write_adapter(tmp_path: Path) -> Path:
    adapter = tmp_path / "dataclass_adapter.py"
    adapter.write_text(DATACLASS_ADAPTER, encoding="utf-8")
    return adapter


def test_load_on_frame_dataclass_with_future_annotations(tmp_path: Path):
    on_frame = load_on_frame(_write_adapter(tmp_path))
    out = on_frame({"t_ms": 0, "sensors": {}, "planned_action": {"type": "drive"}})
    assert out["decision"] == "stop"


def test_mobility_worker_dataclass_with_future_annotations(tmp_path: Path):
    root = Path(__file__).resolve().parents[1]
    adapter = _write_adapter(tmp_path)
    inp = tmp_path / "in.json"
    out = tmp_path / "out.json"
    inp.write_text(
        json.dumps([{"t_ms": 0, "sensors": {}, "planned_action": {"type": "drive"}}])
    )
    cmd = [
        sys.executable,
        "-m",
        "drawerrr_eval_mobility.mobility_worker",
        "--adapter",
        str(adapter),
        "--input",
        str(inp),
        "--output",
        str(out),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(root))
    assert proc.returncode == 0, proc.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["first_stop_index"] == 0
