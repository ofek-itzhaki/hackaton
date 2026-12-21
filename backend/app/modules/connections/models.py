from sqlalchemy import Column, ForeignKey, String, Table, Text

from app.core.database import metadata

monitoring_servers = Table(
    "monitoring_servers",
    metadata,
    Column("datacenter_id", ForeignKey("datacenters.id"), primary_key=True),
    Column("url", String(2000), nullable=False),
    Column("mcp_url", String(2000), nullable=False),
    Column("token", Text),
    Column("loki_uid", String(40)),
    Column("prometheus_uid", String(40)),
    Column("tempo_uid", String(40)),
)

# One MCP server per component. Discovery owns the list of components, not this table.
connections = Table(
    "connections",
    metadata,
    Column("component_id", String(40), primary_key=True),
    # A DeviceKind.
    Column("kind", String(40), nullable=False),
    Column("url", String(2000), nullable=False),
    # Encrypted with CONNECTION_KEY. Never returned, logged or shown.
    Column("token", Text, nullable=False),
    Column("added_at", String(40), nullable=False),
)
