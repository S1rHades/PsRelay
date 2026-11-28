import base64
import struct

import pytest

from psrelay.core import psn


def test_account_id_is_little_endian_base64():
    uid = 1234567890123456789
    got = psn.account_id_from_user_id(str(uid))
    assert base64.b64decode(got) == struct.pack("<Q", uid)
    assert len(got) == 12  # 8 bytes -> 12 base64 chars


def test_authorize_url_points_at_sony_with_remote_play_client():
    u = psn.AUTHORIZE_URL
    assert u.startswith("https://auth.api.sonyentertainmentnetwork.com/2.0/oauth/authorize?")
    assert "client_id=ba495a24-818c-472b-b12d-ff231c1b5745" in u
    assert "redirect_uri=https%3A%2F%2Fremoteplay.dl.playstation.net%2Fremoteplay%2Fredirect" in u


def test_code_from_redirect():
    assert psn.code_from_redirect("https://ca.account.sony.com/api/v1/oauth/authorize?x=1") is None
    assert psn.code_from_redirect(psn.REDIRECT_URI + "?code=v3.AbCdEf&cid=1") == "v3.AbCdEf"
    with pytest.raises(psn.PSNError, match="access_denied"):
        psn.code_from_redirect(psn.REDIRECT_URI + "?error=access_denied")


def test_account_from_code_uses_token_then_info(monkeypatch):
    assert "sessionManager:remotePlaySession.system.update" in psn.SCOPE  # needed for PSN remote play
    monkeypatch.setattr(psn, "exchange_code", lambda c: {"access_token": "AT", "refresh_token": "RT", "expires_in": 3600})
    monkeypatch.setattr(psn, "token_info", lambda t: {"user_id": "42", "online_id": "Player_One"})
    acc = psn.account_from_code("code")
    assert acc.online_id == "Player_One" and acc.refresh_token == "RT"
    assert acc.account_id == psn.account_id_from_user_id(42)
    assert "refresh_token" not in acc.public()


def test_storage_roundtrip_is_not_plaintext(tmp_path):
    p = tmp_path / "psn.bin"
    psn.save(psn.Account("Player_One", "KgAAAAAAAAA=", "42", "secret-refresh"), p)
    assert b"secret-refresh" not in p.read_bytes()
    assert psn.load(p).online_id == "Player_One"
    psn.sign_out(p)
    assert psn.load(p) is None
