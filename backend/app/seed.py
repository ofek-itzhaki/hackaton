from app.core.config import Settings
from app.core.database import database
from app.mocks.knowledge import MockKnowledge

if __name__ == "__main__":
    cfg = Settings()
    if cfg.knowledge_mode != "mock":
        raise SystemExit("Seed is available only in mock knowledge mode")
    db = database(cfg)
    try:
        MockKnowledge(db).seed()
    finally:
        db.dispose()
