"""Runs the MCP server of one Dell server's iDRAC, with a console for faults.

    DELL_MCP_TOKEN=<token> python -m dell_mcp --host-name dellesx01 --component SRV-01 --port 8201

Connect it in Relay under Devices: kind dell_server, URL http://127.0.0.1:8201/mcp and the token.
"""

import argparse
import asyncio
import os
import sys

import uvicorn

from .console import HELP, apply
from .lab import SERVERS
from .server import asgi, build
from .signals import ship_logs
from .state import Machine


async def console(machine: Machine) -> None:
    print(HELP, flush=True)
    while True:
        line = await asyncio.to_thread(sys.stdin.readline)
        if not line:
            return
        if reply := apply(machine, line):
            print(reply, flush=True)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--host-name", choices=sorted(SERVERS), default="dellesx01")
    parser.add_argument(
        "--component", help="The ID Relay and Grafana use for this server. Default: the host name"
    )
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8201)
    parser.add_argument(
        "--logs-url",
        default=os.getenv("OTLP_LOGS_URL"),
        help="OTLP/HTTP logs endpoint, such as http://127.0.0.1:4318/v1/logs. Default: none",
    )
    args = parser.parse_args()
    token = os.getenv("DELL_MCP_TOKEN", "")
    if not token:
        raise SystemExit("Set DELL_MCP_TOKEN to the token Relay will send.")

    machine = Machine(SERVERS[args.host_name], component=args.component)
    app = asgi(build(machine), machine, token)
    server = uvicorn.Server(
        uvicorn.Config(app, host=args.bind, port=args.port, log_level="warning")
    )
    print(
        f"{args.host_name} ({machine.component}) at http://{args.bind}:{args.port}/mcp, "
        f"metrics at /metrics, run {machine.run_id}",
        flush=True,
    )
    tasks = [server.serve(), console(machine)]
    if args.logs_url:
        tasks.append(ship_logs(machine, args.logs_url))
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())
