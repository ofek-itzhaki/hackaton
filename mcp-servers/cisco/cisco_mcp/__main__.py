"""Runs the MCP server of one Cisco server, reading the lab's components API.

    CISCO_MCP_TOKEN=<token> python -m cisco_mcp --component SRV-01 --port 8301

Connect it in Relay under Devices: kind cisco_server, URL http://127.0.0.1:8301/mcp and the token.
"""

import argparse
import os

import uvicorn

from .components import Components
from .server import asgi, build


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument(
        "--api-url",
        default="http://127.0.0.1:8100",
        help="The simulator's address. Default: http://127.0.0.1:8100",
    )
    parser.add_argument(
        "--component",
        default="SRV-01",
        help="The server's ID or alias in the lab, such as SRV-01 or ciscowin02",
    )
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8301)
    args = parser.parse_args()
    token = os.getenv("CISCO_MCP_TOKEN", "")
    if not token:
        raise SystemExit("Set CISCO_MCP_TOKEN to the token Relay will send.")

    lab = Components(args.api_url, args.component)
    print(f"{args.component} at http://{args.bind}:{args.port}/mcp", flush=True)
    uvicorn.run(asgi(build(lab), token), host=args.bind, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
