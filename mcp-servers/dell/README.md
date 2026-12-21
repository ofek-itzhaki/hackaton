# The MCP server of a Dell server

It offers Relay one Dell server of the lab as MCP tools, in the terms an iDRAC uses. One process is one server, as each server has its own iDRAC. Every tool only reads.

It reads the lab simulator's component API, `GET /api/v1/components/{id}` on the simulator's port (8100 by default). That API serves the server's last sample: the same `relay.lab.v1` rows that the simulator exports to Loki and Prometheus, so the tools, the dashboards and the alerts agree. The API keeps no history. This server reads it every 2 seconds and keeps the samples of the current run, so a tool can answer for a simulated second in the past. A new run of the simulator starts an empty history.

The component API is on the simulator's branch `sim/components-api`.

## Run it

It uses the backend's environment. Run `make setup` once, and start the simulator with `make telemetry`.

```sh
export DELL_MCP_TOKEN=<a long random token>    # Relay sends it as a bearer token
make dell-mcp ARGS="--component dellesx01 --port 8201"
make dell-mcp ARGS="--component dellesx02 --port 8202"   # in a second terminal
```

`--simulator-url` changes the simulator's address, `http://127.0.0.1:8100` by default. The server refuses a component that is not a Dell server.

In Relay, open **Devices**, choose the server and connect it: kind `dell_server`, URL `http://127.0.0.1:8201/mcp` and the token. Relay still lists the Dell servers as SRV-01 and SRV-02 in `backend/app/data/discovered.json`, while the simulator calls them dellesx01 and dellesx02 and uses SRV-01 and SRV-02 for the Cisco servers.

## Tools

Each takes `at_s`, a simulated second of the current run, such as the second of the fault. Without it, it reads the simulator now.

| Tool | Answers | From the simulator's rows |
|---|---|---|
| `get_system` | Model, rack, management port, power state, CPU usage, and whether the hardware and the network ports are healthy. Read it first | The item's inventory, `device_up`, `cpu_percent`, `component_up`, `port_up` |
| `get_hardware` | The health of each measured part: fan1, psu1, disk1 and DIMM-A1 | `component_up` |
| `get_network_ports` | Each cabled port's link, segment and cable, the device and port at its other end, and its link changes in the last minute | `port_up` |
| `get_cpu_usage` | CPU usage at the moment and in the samples before it, with the 90% threshold | `cpu_percent` |
| `get_changes` | What changed up to the moment, newest first: power, links, parts, and CPU crossing 90% | Two consecutive samples |

A value the simulator did not report is `null`. A server that is down reports no CPU usage and no parts, and that is not a failure of the parts. A port is flapping at 3 link changes within a minute, as in the simulator's alert rule. An error names what failed, such as "The simulator did not answer", and never the address.

The Relay functions that call these tools are in `backend/app/modules/agent/tools/dell_server.py`. The tests are in `backend/tests/test_dell_mcp.py`, against real answers of the component API in `backend/tests/fixtures/simulator_components.json`.

## Not done yet

- No case of the simulator targets a Dell server. Only `switch-down` shows from the server's side, with vmnic0 and vmhba2 down. A port, a flap, CPU, a failed part or the server down on dellesx01 need new cases in the simulator.
- Changes that happened before this server started, or while it could not read the simulator, are not known.
