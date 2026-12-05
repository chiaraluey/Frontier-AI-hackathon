import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_simulator_fem_matches_beam_theory():
    out = subprocess.run(["node", str(ROOT / "app" / "simulator_test.js")], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stdout + out.stderr
