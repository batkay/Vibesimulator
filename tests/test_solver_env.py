"""The desktop solver interpreter finds the engine package."""

import subprocess
import sys
from pathlib import Path


def test_solver_env_finds_the_package_from_another_folder(tmp_path: Path):
    from pcb_simulator_ui.window.solver_process import _child_env

    env = _child_env().toStringList()
    child = dict(item.split("=", 1) for item in env if "=" in item)
    script = "import pcb_simulator.sim.prepare_worker, pcb_simulator.sim.worker"
    subprocess.check_call([sys.executable, "-c", script], cwd=tmp_path, env=child)


