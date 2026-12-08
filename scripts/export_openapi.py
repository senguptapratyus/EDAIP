"""Write the backend OpenAPI schema to frontend/openapi.json (input for the generated TS client).

Usage:  uv run python scripts/export_openapi.py          write the file
        uv run python scripts/export_openapi.py --check  fail if the committed file is stale (CI)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "frontend" / "openapi.json"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    sys.path.insert(0, str(ROOT / "backend"))
    from app.main import create_app

    schema = json.dumps(create_app().openapi(), indent=2, sort_keys=True) + "\n"
    if args.check:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != schema:
            print(
                "frontend/openapi.json is out of date: run `uv run python scripts/export_openapi.py` "
                "then `npm run gen:api` in frontend/"
            )
            return 1
        print("openapi.json is up to date")
        return 0
    TARGET.write_text(schema, encoding="utf-8", newline="\n")
    print(f"wrote {TARGET.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
