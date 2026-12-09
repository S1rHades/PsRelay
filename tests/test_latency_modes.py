"""Latency modes (v1.95): one choice for the knobs that trade lag for
smoothness, like Asobi's latency modes, with the player's own mix kept."""

import json
import re
from pathlib import Path

from psrelay.core.config import LAG_KEYS, AppConfig, StreamSettings, clean_mix

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "psrelay/ui/web/app.js").read_text(encoding="utf-8")


def test_defaults_are_the_balanced_mode():
    s = StreamSettings().normalised()
    assert (s.present, s.pacing, s.recovery, s.frame_gen) == ("smooth", "adaptive", "smart", "off")
    assert 'balanced: { present: "smooth", pacing: "adaptive", recovery: "smart", frame_gen: "off" }' in JS


def test_modes_only_set_valid_values():
    for mode in ("competitive", "smooth"):
        line = next(l for l in JS.splitlines() if l.strip().startswith(f"{mode}: {{ present:"))
        vals = dict(re.findall(r'(\w+): "(\w+)"', line))
        assert set(vals) == set(LAG_KEYS)
        s = StreamSettings(**vals).normalised()
        assert {k: getattr(s, k) for k in vals} == vals, mode


def test_custom_mix_keeps_only_latency_keys():
    raw = {"present": "immediate", "frame_gen": "linear", "bitrate_mbps": 50, "pacing": 1.5, "x": "y"}
    assert clean_mix(raw, LAG_KEYS) == {"present": "immediate", "frame_gen": "linear"}


def test_custom_mix_survives_a_save_and_load(tmp_path):
    cfg = AppConfig()
    cfg.custom_lag = {"present": "immediate", "recovery": "off"}
    p = tmp_path / "config.json"
    cfg.save(p)
    assert AppConfig.load(p).custom_lag == {"present": "immediate", "recovery": "off"}
    raw = json.loads(p.read_text())
    raw["custom_lag"] = {"present": "immediate", "bitrate_mbps": 50}
    p.write_text(json.dumps(raw))
    assert AppConfig.load(p).custom_lag == {"present": "immediate"}


def test_one_row_per_setting():
    # Occam: the mode row sits on the first page; Lowest lag itself moved under Picture tuning.
    present = [l for l in JS.splitlines() if 'key: "present"' in l]
    assert len(present) == 1 and 'adv: "tune"' in present[0]
    mode = next(l for l in JS.splitlines() if 'key: "lag_mode"' in l)
    assert "adv:" not in mode and "pc: true" in mode
