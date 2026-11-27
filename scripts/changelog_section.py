"""Print one version's section of CHANGELOG.md (used for GitHub Release notes)."""

import re
import sys
from pathlib import Path

tag = sys.argv[1].lstrip("v")
text = Path(__file__).resolve().parents[1].joinpath("CHANGELOG.md").read_text(encoding="utf-8")
m = re.search(rf"^## v{re.escape(tag)}\b.*?$(.*?)(?=^## v|\Z)", text, re.S | re.M)
if not m:
    sys.exit(f"No '## v{tag}' section in CHANGELOG.md")
print(m.group(1).strip())
