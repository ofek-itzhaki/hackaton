from alembic import context

from app.core.config import Settings
from app.core.database import database
from app.modules.incidents.models import metadata as incidents
from app.modules.knowledge.models import metadata as knowledge

metadata = [incidents, knowledge]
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
