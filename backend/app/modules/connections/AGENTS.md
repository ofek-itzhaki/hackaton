# MCP servers of components

Read [the shared rules](../../../../AGENTS.md) first.

A person connects a discovered component to the MCP server of its vendor: a kind, a URL and a fixed token. The model reads it through the vendor tools in `modules/agent/tools/`.

- **Discovery is not written.** `discovery.py` returns the lab list in `app/data/discovered.json`. LLDP discovery implements `Discovery` from `contracts/connections.py` and replaces `LabDiscovery()` in `build()`.
- **The token is a secret.** It is stored as entered in the `connections` table of the local database, and never returned, logged or put in an error. The API says only `token_set`. The service checks the token and the URL itself, so that a rejected value is never quoted back.
- **The URL comes from a person.** Only http or https, with a server name and no credentials. The model never chooses a URL, a token or a tool of the server.
- `core/devices.py` is the only client of these servers. It calls only tools that declare themselves read-only, or that a vendor function trusts explicitly.
- A component without a server is not an error. `read` returns `None`, and the tool says it was not measured.
