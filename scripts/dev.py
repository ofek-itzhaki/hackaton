"""Local development. Stop both child process groups on Ctrl+C or server failure."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
port = int(os.getenv("API_PORT", "8000"))
web = int(os.getenv("WEB_PORT", "3000"))
env = {**os.environ, "RELAY_API_URL": f"http://127.0.0.1:{port}"}
if "--mock" in sys.argv:
    for name in ("AGENT", "TOPOLOGY", "KNOWLEDGE", "INCIDENTS", "INTEGRATIONS"):
        env[name + "_MODE"] = "mock"
    env["DATABASE_URL"] = f"sqlite:///{root}/backend/relay.db"


def stop(*_):
    raise KeyboardInterrupt


signal.signal(signal.SIGTERM, stop)
children = []
try:
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=root / "backend",
        env=env,
        check=True,
    )
    for folder, cmd in [
        (
            "backend",
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--reload",
                "--reload-dir",
                "app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
        ),
        ("frontend", ["pnpm", "dev", "--port", str(web)]),
    ]:
        children.append(subprocess.Popen(cmd, cwd=root / folder, env=env, start_new_session=True))
    while all(p.poll() is None for p in children):
        time.sleep(0.3)
    raise SystemExit(1)
except KeyboardInterrupt:
    pass
finally:
    for p in children:
        try:
            os.killpg(p.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    for p in children:
        try:
            p.wait(timeout=6)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
