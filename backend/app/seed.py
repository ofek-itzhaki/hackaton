from app.core.config import Settings
from app.core.database import database
from app.core.embeddings import Embeddings
from app.demo.examples import DOCUMENTS
from app.modules.knowledge.service import build

if __name__ == "__main__":
    cfg = Settings()
    db = database(cfg)
    try:
        examples = DOCUMENTS if cfg.demo else None
        build(settings=cfg, db=db, embeddings=Embeddings(cfg), examples=examples).seed()
    finally:
        db.dispose()
