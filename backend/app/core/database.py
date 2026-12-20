from sqlalchemy import MetaData, create_engine
from sqlalchemy.pool import StaticPool

from app.core.config import Settings

# Every table registers here, so a foreign key can point at a table of another owner.
metadata = MetaData()


def database(settings: Settings):
    url = settings.database_url
    if url.startswith("sqlite"):
        options = {"poolclass": StaticPool} if ":memory:" in url else {}
        return create_engine(url, connect_args={"check_same_thread": False}, **options)
    return create_engine(url, pool_pre_ping=True)
