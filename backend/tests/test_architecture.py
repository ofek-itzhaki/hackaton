"""Who may import whom. A failure names the file and the import to move.

contracts  <-  core  <-  modules/<domain>  <-  main
"""

import ast
from pathlib import Path

APP = Path(__file__).parents[1] / "app"
# The one file of core that knows every module. It connects them.
WIRING = "core/dependencies.py"


def imports(path: Path) -> set[str]:
    """Absolute names of the app modules that a file imports."""
    package = ["app", *path.relative_to(APP).parts[:-1]]
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - node.level + 1] if node.level else []
            found.add(".".join([*base, *filter(None, [node.module])]))
    return {name for name in found if name == "app" or name.startswith("app.")}


# The fixed rules of the demo. Only the file that chooses the agent may know them.
DEMO_AGENT = {"app.modules.agent.rules", "app.modules.agent.readings"}
KNOWS_DEMO = {
    "modules/agent/service.py",
    "modules/agent/rules.py",
    "modules/agent/readings.py",
}


def broken_rules() -> list[str]:
    broken = []
    for path in sorted(APP.rglob("*.py")):
        file = path.relative_to(APP).as_posix()
        layer, _, rest = file.partition("/")
        for name in sorted(imports(path)):
            if layer == "contracts":
                ok = name.startswith("app.contracts")
            elif layer == "core":
                ok = file == WIRING or not name.startswith(("app.modules", "app.main"))
            elif layer == "modules":
                domain = rest.split("/")[0]
                ok = not name.startswith(("app.modules", "app.main")) or name.startswith(
                    f"app.modules.{domain}"
                )
            else:
                ok = True
            if not ok:
                broken.append(f"{file} imports {name}")
    return broken


def test_imports_point_one_way():
    """Contracts know nothing. Core knows no module. A module knows no other module.

    Another module is reached through its Protocol in contracts and `services(request)`.
    """
    assert broken_rules() == []


def test_the_live_agent_does_not_import_the_demo():
    found = {path.relative_to(APP).as_posix(): imports(path) for path in APP.rglob("*.py")}
    assert {file for file, names in found.items() if names & DEMO_AGENT} <= KNOWS_DEMO
