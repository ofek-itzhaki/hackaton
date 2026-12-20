from app.core.config import Settings
from app.core.database import database
from app.modules.knowledge.service import build

if __name__ == "__main__":
    cfg = Settings()
    db = database(cfg)
    try:
        build(settings=cfg, db=db).seed()
    finally:
        db.dispose()
