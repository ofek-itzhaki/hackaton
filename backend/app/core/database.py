import sqlite_vec
from sqlalchemy import MetaData, create_engine, event
from sqlalchemy.pool import StaticPool

from app.core.config import Settings

# Every table registers here, so a foreign key can point at a table of another owner.
metadata = MetaData()


def database(settings: Settings):
    url = settings.database_url
    if url.startswith("sqlite"):
        options = {"poolclass": StaticPool} if ":memory:" in url else {}
        engine = create_engine(url, connect_args={"check_same_thread": False}, **options)
        event.listen(engine, "connect", _load_vectors)
        return engine
    return create_engine(url, pool_pre_ping=True)


def _load_vectors(connection, _record) -> None:
    """Adds vec_distance_cosine and the other sqlite-vec functions to each connection."""
    connection.enable_load_extension(True)
    sqlite_vec.load(connection)
    connection.enable_load_extension(False)
