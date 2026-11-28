"""Split a built PSRelay into update parts (used by the release workflow).

    python scripts/make_parts.py dist/PSRelay 1.16 parts/

  - writes a COMPONENT id file into each big folder that rarely changes
    (chiaki-ng/, engine/): a hash of its contents
  - parts/PSRelay-v1.16-app.zip      everything except those folders (small)
  - parts/<name>-<id>.zip            one per component
  - parts/manifest.json              versions, ids, sizes and SHA-256 of each

The in-app updater downloads the app part, plus a component only when its id
differs from the installed one; unchanged components are moved over from the
current install. The full PSRelay-v1.16-win64.zip is still published for
manual installs and for older PSRelay versions' updaters.
"""

import hashlib
import json
import sys
import zipfile
from pathlib import Path

COMPONENTS = ("chiaki-ng", "engine")


def folder_id(folder: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(folder.rglob("*")):
        if p.is_file() and p.name != "COMPONENT":
            h.update(p.relative_to(folder).as_posix().encode() + b"\0")
            h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()[:16]


def zip_dir(src: Path, dest: Path, base: Path, skip=()) -> None:
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(src.rglob("*")):
            rel = p.relative_to(base)
            if p.is_file() and not any(rel.parts[: len(s.parts)] == s.parts for s in skip):
                z.write(p, rel.as_posix())


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(build: str, version: str, out: str) -> None:
    build_dir, out_dir = Path(build), Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"version": version, "components": {}}
    present = []
    for name in COMPONENTS:
        folder = build_dir / name
        if not folder.is_dir():
            continue
        cid = folder_id(folder)
        (folder / "COMPONENT").write_text(cid, encoding="ascii")
        z = out_dir / f"{name}-{cid}.zip"
        zip_dir(folder, z, folder)
        manifest["components"][name] = {"id": cid, "asset": z.name, "sha256": sha256(z), "size": z.stat().st_size}
        present.append(Path(build_dir.name) / name)
    app = out_dir / f"PSRelay-v{version}-app.zip"
    zip_dir(build_dir, app, build_dir.parent, skip=present)
    manifest["app"] = {"asset": app.name, "sha256": sha256(app), "size": app.stat().st_size}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    for k, v in [("app", manifest["app"]), *manifest["components"].items()]:
        print(f"{k}: {v['asset']} {v['size'] / 1e6:.1f} MB")


if __name__ == "__main__":
    main(*sys.argv[1:4])
