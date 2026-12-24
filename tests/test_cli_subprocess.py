import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
A = ROOT / "tests" / "fixtures" / "small" / "a.log"


def test_module_smoke() -> None:
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    out = subprocess.run(
        [sys.executable, "-m", "log_sieve", "mine", str(A)], capture_output=True, text=True, check=False, env=env
    )
    assert out.returncode == 0
    assert out.stdout.startswith("9 parsed lines, 1 unparsed, 4 templates.")
