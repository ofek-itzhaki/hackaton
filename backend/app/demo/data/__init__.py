"""One recorded run per scenario, and the invented documents."""

import json
from pathlib import Path

folder = Path(__file__).parent
frames = json.loads((folder / "frames.json").read_text())
calls = json.loads((folder / "calls.json").read_text())
