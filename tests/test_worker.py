import json
import subprocess
import sys
from pathlib import Path


def test_mobility_worker_command(tmp_path: Path):
    root = Path(__file__).resolve().parents[1]
    adapter = root / "examples/always_stop/adapter.py"
    inp = tmp_path / "in.json"
    out = tmp_path / "out.json"
    inp.write_text(
        json.dumps(
            [
                {"t_ms": 0, "sensors": {}, "planned_action": {"type": "drive"}},
            ]
        )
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