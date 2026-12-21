from sqlalchemy import Column, String, Table, Text

from app.core.database import metadata

# One MCP server per component. Discovery owns the list of components, not this table.
connections = Table(
    "connections",
    metadata,
    Column("component_id", String(40), primary_key=True),
    # A DeviceKind.
    Column("kind", String(40), nullable=False),
    Column("url", String(2000), nullable=False),
    # Stored as entered, in the local database. Never returned, logged or shown.
    Column("token", Text, nullable=False),
    Column("added_at", String(40), nullable=False),
)
