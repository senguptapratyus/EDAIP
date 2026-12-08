"""Refresh the "Vendored file hashes (after changes)" tables in docs/PROVENANCE.md.

Run after any change to packages/*/vendored (each change also needs an `# EDAIP:` comment and a row
in the "Changes after copying" table; this script only updates the hashes).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "PROVENANCE.md"
DIRS = {
    "packages/data_quality/edaip_dq/vendored": "",
    "packages/mapping/edaip_mapping/vendored": "vendored/",
}


def main() -> None:
    text = DOC.read_text(encoding="utf-8")
    for folder, prefix in DIRS.items():
        for path in sorted((ROOT / folder).glob("*.py")):
            if path.name == "__init__.py":
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            name = f"{prefix}{path.name}"
            pattern = re.compile(rf"^\| `{re.escape(name)}` \| `[0-9a-f]{{64}}` \|$", re.M)
            text, n = pattern.subn(f"| `{name}` | `{digest}` |", text)
            if n == 0:
                print(f"no hash row for {name} (add one by hand)")
    DOC.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
