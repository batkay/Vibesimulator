"""UI modules may import the engine. The engine must not import the UI."""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "pcb_simulator_ui"


def _modules() -> dict[str, tuple[Path, bool]]:
    modules = {}
    for path in UI.rglob("*.py"):
        parts = path.with_suffix("").relative_to(ROOT).parts
        is_package = parts[-1] == "__init__"
        modules[".".join(parts[:-1] if is_package else parts)] = (path, is_package)
    return modules


def _graph() -> dict[str, set[str]]:
    modules = _modules()

    def known(name: str) -> str:
        while name and name not in modules:
            name = name.rpartition(".")[0]
        return name

    graph = {}
    for name, (path, is_package) in modules.items():
        package = name if is_package else name.rpartition(".")[0]
        deps = set()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom):
                if node.level:
                    base = package.split(".")
                    base = base[: len(base) - node.level + 1]
                    target = ".".join(base + ([node.module] if node.module else []))
                else:
                    target = node.module or ""
                for alias in node.names:
                    child = f"{target}.{alias.name}"
                    deps.add(child if child in modules else known(target))
            elif isinstance(node, ast.Import):
                deps.update(known(alias.name) for alias in node.names)
        graph[name] = {dep for dep in deps if dep in modules and dep != name}
    return graph


def _cycles(graph: dict[str, set[str]]) -> list[list[str]]:
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    found: list[list[str]] = []

    def visit(node: str) -> None:
        index[node] = low[node] = len(index)
        stack.append(node)
        on_stack.add(node)
        for dep in graph[node]:
            if dep not in index:
                visit(dep)
                low[node] = min(low[node], low[dep])
            elif dep in on_stack:
                low[node] = min(low[node], index[dep])
        if low[node] == index[node]:
            group = []
            while True:
                member = stack.pop()
                on_stack.discard(member)
                group.append(member)
                if member == node:
                    break
            if len(group) > 1:
                found.append(sorted(group))

    for node in graph:
        if node not in index:
            visit(node)
    return found


def test_ui_package_has_no_import_cycles():
    assert _cycles(_graph()) == []


def test_engine_does_not_import_the_ui():
    engine = ROOT / "engine"
    script = (
        "import pcb_simulator, pcb_simulator.sim.worker, pcb_simulator.sim.prepare_worker, sys; "
        "assert not any(name.startswith('PySide6') or name.startswith('pcb_simulator_ui') for name in sys.modules)"
    )
    subprocess.check_call([sys.executable, "-c", script], cwd=engine)
