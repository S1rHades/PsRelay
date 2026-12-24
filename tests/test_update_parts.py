"""Update parts: only changed components are downloaded."""

import importlib.util
import json
import zipfile
from pathlib import Path

from psrelay.core import updater

spec = importlib.util.spec_from_file_location("make_parts", Path(__file__).parents[1] / "scripts" / "make_parts.py")
make_parts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_parts)


def fake_build(root: Path, engine_text="engine v1") -> Path:
    b = root / "PSRelay"
    (b / "_internal").mkdir(parents=True)
    (b / "PSRelay.exe").write_bytes(b"exe")
    (b / "_internal" / "lib.dll").write_bytes(b"lib")
    (b / "engine").mkdir()
    (b / "engine" / "psrelay-engine.exe").write_text(engine_text)
    (b / "chiaki-ng").mkdir()
    (b / "chiaki-ng" / "chiaki.exe").write_text("chiaki")
    return b


def test_parts_split_the_build_and_ids_follow_content(tmp_path):
    b = fake_build(tmp_path / "a")
    make_parts.main(str(b), "1.16", str(tmp_path / "parts"))
    m = json.loads((tmp_path / "parts" / "manifest.json").read_text())
    with zipfile.ZipFile(tmp_path / "parts" / m["app"]["asset"]) as z:
        names = z.namelist()
    assert "PSRelay/PSRelay.exe" in names and not any("engine/" in n or "chiaki-ng/" in n for n in names)
    assert (b / "engine" / "COMPONENT").read_text() == m["components"]["engine"]["id"]
    b2 = fake_build(tmp_path / "b", engine_text="engine v2")
    make_parts.main(str(b2), "1.17", str(tmp_path / "parts2"))
    m2 = json.loads((tmp_path / "parts2" / "manifest.json").read_text())
    assert m2["components"]["chiaki-ng"]["id"] == m["components"]["chiaki-ng"]["id"]  # unchanged
    assert m2["components"]["engine"]["id"] != m["components"]["engine"]["id"]  # changed


def test_only_changed_components_are_downloaded(tmp_path, monkeypatch):
    old = fake_build(tmp_path / "installed")
    make_parts.main(str(old), "1.16", str(tmp_path / "old-parts"))  # writes COMPONENT ids into the install
    new = fake_build(tmp_path / "new", engine_text="engine v2")
    parts = tmp_path / "parts"
    make_parts.main(str(new), "1.17", str(parts))
    files = {p.name: p for p in parts.iterdir()}
    fetched = []

    class Resp:
        def __init__(self, path):
            self.f = open(path, "rb")

        def read(self, n=-1):
            return self.f.read(n)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.f.close()

    def fake_open(url, token, accept, timeout=15, start=0):
        fetched.append(url)
        return Resp(files[url])

    monkeypatch.setattr(updater, "_open", fake_open)
    monkeypatch.setattr(updater, "install_dir", lambda: old)
    rel = updater.Release("1.17", "v1.17", "", "PSRelay-v1.17-win64.zip", "full", 0, None, "", "manifest.json",
                          {n: (n, p.stat().st_size) for n, p in files.items()})
    new_build, carry = updater.download_parts(rel, tmp_path / "updates", "", None)
    assert carry == ["chiaki-ng"]  # same id as installed: moved over, not downloaded
    assert not any(u.startswith("chiaki-ng-") for u in fetched)
    assert (new_build / "engine" / "psrelay-engine.exe").read_text() == "engine v2"
    assert (new_build / "PSRelay.exe").exists() and not (new_build / "chiaki-ng").exists()
    script = updater.build_swap_script(1, old, new_build, tmp_path / "u.log", carry)
    assert "'chiaki-ng'" in script and "Move-Item -Path $from" in script


def test_release_without_parts_uses_the_full_zip():
    rel = updater.Release("1.15", "v1.15", "", "PSRelay-v1.15-win64.zip", "full", 1, None, "")
    assert updater.download_parts(rel, Path("."), "", None) is None
