# The MCP server of a Dell server

It answers as the iDRAC of one Dell server in the lab would, in the names of its Redfish API. One process is one server. A console takes the faults a person starts. Every tool only reads.

The lab and its cabling come from `relay-lab-environment.xlsx`. They are in `dell_mcp/lab.py`.

| Server | Rack | Network, path a / b | Fibre Channel, path a / b | iDRAC |
|---|---|---|---|---|
| dellesx01 | C01 | vmnic0 → SW-01 Eth1/21, vmnic1 → SW-02 Eth1/21 | vmhba2 → SW-01 fc1/43, vmhba3 → SW-02 fc1/43 | sw-mgmt Eth1/8 |
| dellesx02 | C02 | vmnic0 → SW-01 Eth1/22, vmnic1 → SW-02 Eth1/22 | vmhba2 → SW-01 fc1/44, vmhba3 → SW-02 fc1/44 | sw-mgmt Eth1/9 |

## Run it

It uses the backend's environment. Run `make setup` once.

```sh
export DELL_MCP_TOKEN=<a long random token>     # Relay sends it as a bearer token
make dell-mcp ARGS="--host-name dellesx01 --component SRV-01 --port 8201"
make dell-mcp ARGS="--host-name dellesx02 --component SRV-02 --port 8202"   # in a second terminal
```

`--component` is the ID that Relay and Grafana know the server by. It has to be an ID in `backend/app/data/topology.json`, or the alerts of the server join no incident. Add `--logs-url http://127.0.0.1:4318/v1/logs` to send the log records to Loki through OTLP.

In Relay, open **Devices**, choose the server and connect it: kind `dell_server`, URL `http://127.0.0.1:8201/mcp` and the token.

## Faults

Type them in the console. Each one starts now and lasts until `clear`.

| Command | What happens | Alert rule |
|---|---|---|
| `down vmnic0` | The link of a port goes down. Also `vmnic1`, `vmhba2`, `vmhba3` | 8. Port down |
| `flap vmnic1` | The link goes down and up every 10 seconds | 9. Port flapping |
| `cpu 97` | CPU usage stays at 97% | 10. CPU over 90% |
| `fail psu1` | A unit fails: `fan1`..`fan6`, `psu1`, `psu2`, `dimm-a1`..`dimm-b4`, `disk0`, `disk1` | 11. Component down |
| `off`, `on` | The server powers off, or on again | 12. Server down |
| `clear [name]` | Ends the fault of one unit, port or `cpu`, or all of them | |
| `status` | The faults that are active now | |

## Tools

Each takes `at`, an ISO time with a zone, to read a moment in the past, such as the start of an alert. Without it they read the present. The record begins when the process starts and ends when it stops.

| Tool | Answers |
|---|---|
| `get_system` | Power state, CPU usage and the health of each part. Read it first |
| `get_thermal` | Each fan's speed and health, and the temperatures |
| `get_power` | Each power supply, the power consumed and the redundancy |
| `get_memory` | Each DIMM's health |
| `get_storage` | Each drive and the mirrored boot volume |
| `get_network_ports` | Each port's link, its link changes in 5 minutes and the switch port the cabling plan names |
| `get_cpu_usage` | CPU usage at the moment and every 15 seconds before it |
| `get_lifecycle_log` | The Lifecycle Log up to the moment, newest first |

A value that was not measured is `null`. The CPU usage of a server that is off is `null`, not 0. The message IDs in the log imitate iDRAC's. They are not its full catalog.

## What Grafana gets

- **Metrics** at `GET /metrics`, without the token: `relay_server_up`, `relay_server_cpu_usage_percent`, `relay_server_unit_healthy`, `relay_server_port_up` and `relay_server_port_link_changes_total`. The names are the same for every server vendor, with a `vendor` label. Add the job in `../grafana/prometheus-scrape.yaml` to Prometheus.
- **Log records** in the relay.v1 schema, with `service_name=relay-simulations` and `source=servers`. Hardware, link and power changes are of kind `syslog`, CPU usage over the threshold of kind `pressure`. Relay's Loki reader accepts them as they are.
- **Alert rules** 8 to 12 in `../grafana/server-alerts.yaml`, with the labels `project=relay`, `component` and `severity`.

## Not done yet

- The clock is this process's own. It does not follow the run of the lab's telemetry source, so a fault here is not part of `start network` or `start server`.
- The alert rules and the scrape job were not tried against a running Grafana and Prometheus.
