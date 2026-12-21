# The MCP server of a Cisco server

It answers as the CIMC of one Cisco UCS C240 M7 in the lab would. It reads the lab simulator's components API, sends only GET requests and keeps nothing. One process is one server. Every tool only reads.

| Server | Alias | Rack | Network, path a / b | Fibre Channel, path a / b | CIMC |
|---|---|---|---|---|---|
| ciscowin01 | SRV-01 | C01 | VIC port 1 → SW-01 Eth1/31, VIC port 2 → SW-02 Eth1/31 | HBA Port 0 → SW-01 fc1/45, Port 1 → SW-02 fc1/45 | sw-mgmt Eth1/10 |
| ciscowin02 | SRV-02 | C02 | VIC port 1 → SW-01 Eth1/32, VIC port 2 → SW-02 Eth1/32 | HBA Port 0 → SW-01 fc1/46, Port 1 → SW-02 fc1/46 | sw-mgmt Eth1/11 |

The cabling is not written here. Every answer takes it from the simulator.

## Run it

It uses the backend's environment. Run `make setup` once. The simulator's components API has to run first, on port 8100 by default.

```sh
export CISCO_MCP_TOKEN=<a long random token>     # Relay sends it as a bearer token
cd mcp-servers/cisco
../../backend/.venv/bin/python -m cisco_mcp --component SRV-01 --port 8301
../../backend/.venv/bin/python -m cisco_mcp --component SRV-02 --port 8302   # in a second terminal
```

`--api-url` points at another simulator. The default is `http://127.0.0.1:8100`. `--bind` sets the address to listen on, `127.0.0.1` by default.

In Relay, open **Devices**, choose the server and connect it: kind `cisco_server`, URL `http://127.0.0.1:8301/mcp` and the token.

## Tools

The API keeps no history, so each tool reads the present. Each answer carries `AsOfSeconds`, the simulated second, and `ObservedAt`, the wall clock time of that sample.

A value the simulator did not report is `null`, never 0. When the server is off, its parts, CPU and write time are `null`.

| Tool | Answers | From the observations |
|---|---|---|
| `get_system` | Power state, overall health, failed parts, model, rack, management address, operating system | `online` (`device_up`), `component_up`, the item's identity, `servers`/`system` |
| `get_hardware` | The health of each part: `fan1`, `psu1`, `disk1`, `DIMM-A1` | `lab`/`component_up`, where `value` 1 is OK and 0 is Critical |
| `get_network_ports` | The link of each port with its peer, purpose, speed and segment, and the operating system's counters | `lab`/`port_up` (`value`, `peer`, `peer_port`, `link_id`), `servers`/`nic` |
| `get_performance` | CPU usage, the time a write of the service takes, local wait, runnable tasks, memory usage | `lab`/`cpu_percent`, `lab`/`write_ms`, `servers`/`host` |

There is no event log, because the API shows an event only in the tick that made it. The simulator's MCP tools hold the history.

## What it refuses

| Case | Error |
|---|---|
| A component the simulator does not know | "The lab knows no component …" |
| A simulator with no samples yet | "The lab has no samples yet" |
| A component that is not a Cisco server | "… is not a Cisco server" |

The errors never name the API's address.
