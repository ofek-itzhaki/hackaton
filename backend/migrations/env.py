from alembic import context

# Importing a file of tables registers them on the metadata.
import app.core.archive
import app.modules.connections.models
import app.modules.incidents.models
import app.modules.integrations.models
import app.modules.knowledge.models  # noqa: F401
from app.core.config import Settings
from app.core.database import database, metadata

cfg = Settings()
if context.is_offline_mode():
    context.configure(url=cfg.database_url, target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = database(cfg)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
