"""Other Remote Play apps are never named in this repo (the user's rule,
10 Dec 2026): not in the app's text, the README, the CHANGELOG (it becomes
the release notes), comments or tests. Comparisons stay in private notes.
The names are kept ROT13 here so this file doesn't name them either."""
import codecs
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAMES = [codecs.decode(n, "rot13") for n in ("ckcynl", "nfbov")]


def tracked_files():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [ROOT / p for p in out.splitlines() if p]


def test_no_other_app_is_named():
    pattern = re.compile("|".join(NAMES), re.IGNORECASE)
    hits = []
    for path in tracked_files():
        if not path.is_file():
            continue
        if pattern.search(path.name):
            hits.append(str(path.relative_to(ROOT)))
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if pattern.search(line):
                hits.append(f"{path.relative_to(ROOT)}:{i}")
    assert not hits, "Another Remote Play app is named in: " + ", ".join(hits[:20])
