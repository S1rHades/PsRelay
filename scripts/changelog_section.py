"""Write one version's section of CHANGELOG.md (used for GitHub Release notes).

  python scripts/changelog_section.py v1.1 release-notes.md

Writes UTF-8 to the file directly; the Windows console encoding can't print
characters like "→".
"""

import re
import sys
from pathlib import Path

tag = sys.argv[1].lstrip("v")
text = Path(__file__).resolve().parents[1].joinpath("CHANGELOG.md").read_text(encoding="utf-8")
m = re.search(rf"^## v{re.escape(tag)}\b.*?$(.*?)(?=^## v|\Z)", text, re.S | re.M)
if not m:
    sys.exit(f"No '## v{tag}' section in CHANGELOG.md")
notes = m.group(1).strip() + "\n"
if len(sys.argv) > 2:
    Path(sys.argv[2]).write_text(notes, encoding="utf-8")
else:
    sys.stdout.buffer.write(notes.encode("utf-8"))
