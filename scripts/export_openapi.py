"""Write the OpenAPI document used to generate the TypeScript contracts."""

import json
from pathlib import Path

from musiclens_api.main import app

TARGET = Path(__file__).resolve().parents[1] / "apps" / "web" / "src" / "api" / "openapi.json"
TARGET.parent.mkdir(parents=True, exist_ok=True)
TARGET.write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(TARGET)
