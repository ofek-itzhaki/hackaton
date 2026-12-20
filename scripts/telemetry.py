"""Runs the lab telemetry source from its own repository.

make telemetry         interactive console. Type "start network" and press Enter.
make telemetry-record  refreshes backend/tests/fixtures/telemetry.json after a telemetry change.
"""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

root = Path(__file__).resolve().parents[1]
REPO = "https://gitlab.com/nasa-team/hackaton-simulations.git"
FIXTURE = root / "backend/tests/fixtures/telemetry.json"
CASES = ["network", "server", "ha", "port"]
TIMES = [60, 90, 120, 210]
CALLS = [
    ("servers_compare_writes", {}),
    ("get_cpu_information", {"server_id": "SRV-01"}),
    ("get_cpu_information", {"server_id": "SRV-02"}),
    ("get_nd_fabric_network_analytics", {"switch_id": "SW-01"}),
    ("get_nd_fabric_network_analytics", {"switch_id": "SW-02"}),
    ("get_nd_unified_topology", {}),
    ("health_summary", {}),
    ("checkpoint_get_sync", {}),
    ("checkpoint_get_denies", {"service": "files-a"}),
    ("get_volume_performance", {}),
    ("get_lifs", {}),
    ("get_network_ports", {}),
    ("get_lldp_neighbors", {}),
]


def folder() -> Path:
    shared = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=root,
        capture_output=True,
        text=True,
    ).stdout.strip()
    # In a worktree the neighbor of the main checkout is the one that matters.
    main = Path(shared).parent if shared else root
    path = Path(os.getenv("TELEMETRY_DIR") or main.parent / "hackaton-simulations").expanduser()
    if not (path / "relay/main.py").exists():
        raise SystemExit(
            f"No telemetry source in {path}. Clone it there, or set TELEMETRY_DIR:\n  git clone {REPO} {path}"
        )
    return path


def command(config: Path):
    run = ["uv", "run", "--frozen", "python", "-u", "-m", "relay.main", "--config"]
    return [*run, str(config)]


def console():
    path = folder()
    config = path / "plans/lgtm.local.json"
    if not config.exists():
        shutil.copyfile(path / "plans/lgtm.example.json", config)
        print("Created", config, flush=True)
    print('Type "start network", "start server", "start ha" or "start port".', flush=True)
    os.chdir(path)
    os.execvp("uv", command(config))


@contextmanager
def background(port: int, speed: int):
    """A private telemetry. Yields a function that sends console commands."""
    path = folder()
    config = json.loads((path / "plans/lgtm.example.json").read_text())
    config["simulation"] = {"mcp_port": port, "speed": speed}
    config["otlp"]["logs_url"] = "http://127.0.0.1:9/v1/logs"  # Nothing reaches Grafana.
    with tempfile.TemporaryDirectory() as temp:
        file = Path(temp) / "config.json"
        file.write_text(json.dumps(config))
        process = subprocess.Popen(
            command(file),
            cwd=path,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )

        def send(line):
            process.stdin.write(line + "\n")
            process.stdin.flush()

        try:
            yield send
        finally:
            process.terminate()
            process.wait(timeout=20)


async def record():
    sys.path.insert(0, str(root / "backend"))
    from app.core.telemetry import Telemetry, TelemetryError

    port = 8198
    telemetry = Telemetry(f"http://127.0.0.1:{port}/mcp")
    tools, cases = {}, {}
    with background(port, speed=50) as send:
        for _ in range(60):
            try:
                async with telemetry.session():
                    break
            except TelemetryError:
                await asyncio.sleep(0.5)
        for case in CASES:
            send("start " + case)
            await asyncio.sleep(TIMES[-1] / 50 + 1.5)
            async with telemetry.session() as reader:
                rows = []
                for at_s in TIMES:
                    for name, arguments in CALLS:
                        arguments = {**arguments, "at_s": at_s}
                        result = await reader.call(name, **arguments)
                        rows.append([name, arguments, result.model_dump()])
                        tools[name] = reader.tools[name].model_dump(mode="json", exclude_none=True)
                cases[case] = rows
    lines = [
        json.dumps(case) + ": [\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]"
        for case, rows in cases.items()
    ]
    FIXTURE.parent.mkdir(exist_ok=True)
    body = '{"tools": ' + json.dumps(list(tools.values())) + ',\n"cases": {\n'
    FIXTURE.write_text(body + ",\n".join(lines) + "\n}}\n")
    print("Recorded", sum(map(len, cases.values())), "calls in", FIXTURE)


if __name__ == "__main__":
    if sys.argv[1:] == ["record"]:
        asyncio.run(record())
    else:
        console()
