"""Runs the MCP server of one Dell server in the lab.

    DELL_MCP_TOKEN=... python -m dell_mcp --component dellesx01 --port 8201

Connect it in Relay under Devices: kind dell_server, URL http://127.0.0.1:8201/mcp and the token.
"""

import argparse
import asyncio
import os

import uvicorn

from .components import Components
from .history import History
from .server import asgi, build, keep_polling


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--component", required=True, help="The simulator's ID, such as dellesx01")
    parser.add_argument(
        "--simulator-url",
        default="http://127.0.0.1:8100",
        help="The lab simulator, whose component API is at /api/v1/components",
    )
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8201)
    args = parser.parse_args()
    token = os.getenv("DELL_MCP_TOKEN", "")
    if not token:
        raise SystemExit("Set DELL_MCP_TOKEN to the token Relay will send.")

    components = Components(args.simulator_url, args.component)
    history = History()
    app = asgi(build(components, history), token)
    server = uvicorn.Server(
        uvicorn.Config(app, host=args.bind, port=args.port, log_level="warning")
    )
    print(f"{args.component} at http://{args.bind}:{args.port}/mcp", flush=True)
    poller = asyncio.create_task(keep_polling(components, history))
    try:
        await server.serve()
    finally:
        poller.cancel()


if __name__ == "__main__":
    asyncio.run(main())
