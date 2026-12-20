from sqlalchemy import Column, MetaData, String, Table, Text

metadata = MetaData()
documents = Table(
    "documents",
    metadata,
    Column("id", String(40), primary_key=True),
    Column("name", String(255), nullable=False),
    Column("scope", String(60), nullable=False),
    Column("content", Text, nullable=False),
)
