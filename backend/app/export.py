import json

from app.core.config import ROOT
from app.main import app

if __name__ == "__main__":
    (ROOT.parent / "docs/openapi.json").write_text(
        json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"
    )
