"""Release builds: put the logs upload token (repository secret
LOGS_UPLOAD_TOKEN) into the app, obfuscated, so stream logs can go to the
private S1rHades/PsRelay-logs repository (psrelay/core/logupload.py and, on
the TV, LogUpload.kt).

Obfuscation only keeps the token out of plain-text searches: anyone with the
app can still recover it. That's why it must be a fine-grained token that
can do nothing but read and write PsRelay-logs.

Writes psrelay/core/_logs_key.py and android/app/src/main/assets/logs.key
(both git-ignored). Without the secret it writes nothing and the apps keep
their logs queued.
"""

import base64
import os
import sys
from pathlib import Path

OBF = b"PSRelay-logs"  # the same in logupload.py and LogUpload.kt


def obfuscate(token: str) -> str:
    raw = token.encode()
    return base64.b64encode(bytes(b ^ OBF[i % len(OBF)] for i, b in enumerate(raw))).decode()


def main() -> int:
    tok = os.environ.get("LOGS_UPLOAD_TOKEN", "").strip()
    root = Path(__file__).resolve().parent.parent
    if not tok:
        print("::warning::No LOGS_UPLOAD_TOKEN secret: this build keeps stream logs queued instead of uploading them.")
        return 0
    blob = obfuscate(tok)
    targets = sys.argv[1:] or ["windows", "android"]
    if "windows" in targets:
        (root / "psrelay/core/_logs_key.py").write_text(f'KEY = "{blob}"\n', encoding="ascii")
    if "android" in targets:
        assets = root / "android/app/src/main/assets"
        assets.mkdir(parents=True, exist_ok=True)
        (assets / "logs.key").write_text(blob, encoding="ascii")
    print(f"Logs upload token written for: {', '.join(targets)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
