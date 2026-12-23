"""PSN sign-in, the way chiaki-ng does it.

The user signs in on Sony's own page (in a PSRelay window); PSRelay never sees
the password. Sony then redirects to the Remote Play redirect URL with a
one-time `code`, which PSRelay exchanges for a token and reads the account's
user ID from. The PSN *account ID* that Remote Play pairing needs is that
user ID as 8 little-endian bytes, base64-encoded.

Stored afterwards (encrypted for the Windows user, see secrets.py):
online ID, account ID and the refresh token, so the user signs in once.

These endpoints and the Remote Play client were checked against Sony's
servers: the authorize URL leads to Sony's sign-in page, and the token and
token-info endpoints accept this client and reject bad codes/tokens.
"""

from __future__ import annotations

import base64
import http.client
import json
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

from .config import app_dir

# Sony's PS Remote Play OAuth client, as used by chiaki-ng.
CLIENT_ID = "ba495a24-818c-472b-b12d-ff231c1b5745"
CLIENT_SECRET = "mvaiZkRsAsI1IBkY"
REDIRECT_URI = "https://remoteplay.dl.playstation.net/remoteplay/redirect"
AUTH_BASE = "https://auth.api.sonyentertainmentnetwork.com/2.0/oauth"
# Same scopes as chiaki-ng (gui/include/psnaccountid.h, gui/src/psntoken.cpp): the
# extra three are what its "remote connection via PSN" needs.
SCOPE = "psn:clientapp referenceDataService:countryConfig.read pushNotification:webSocket.desktop.connect sessionManager:remotePlaySession.system.update"

AUTHORIZE_URL = AUTH_BASE + "/authorize?" + urllib.parse.urlencode({
    "service_entity": "urn:service-entity:psn",
    "response_type": "code",
    "client_id": CLIENT_ID,
    "redirect_uri": REDIRECT_URI,
    "scope": SCOPE,
    "request_locale": "en_US",
    "ui": "pr",
    "service_logo": "ps",
    "layout_type": "popup",
    "smcid": "remoteplay",
    "prompt": "always",
    "PlatformPrivacyWs1": "minimal",
})


# PSN connections (chiaki-ng lib/src/remote/holepunch.c) only accept a token
# that was signed in with a "duid": an ID for this PC, passed to the sign-in
# page. Same format as chiaki_holepunch_generate_client_device_uid.
DUID_PREFIX = "0000000700410080"


def new_duid() -> str:
    import secrets as _s

    return DUID_PREFIX + _s.token_hex(16)


def authorize_url(duid: str) -> str:
    return AUTHORIZE_URL + "&" + urllib.parse.urlencode({"duid": duid})


class PSNError(Exception):
    """A message that can be shown to the user as-is. .transient: Sony couldn't
    be reached or was busy, so trying again soon can work."""

    def __init__(self, msg: str, transient: bool = False):
        super().__init__(msg)
        self.transient = transient


@dataclass
class Account:
    online_id: str
    account_id: str  # base64, what Remote Play pairing asks for
    user_id: str
    refresh_token: str = ""
    signed_in_at: float = 0.0
    auth_token: str = ""
    expires_at: float = 0.0
    duid: str = ""  # the PC ID the sign-in was made with; empty = signed in before v1.13

    @property
    def remote_ready(self) -> bool:
        """Usable for PSN connections (away from home)."""
        return bool(self.duid)

    def public(self) -> dict:
        return {"online_id": self.online_id, "account_id": self.account_id, "remote_ready": self.remote_ready}


def account_id_from_user_id(user_id) -> str:
    return base64.b64encode(struct.pack("<Q", int(user_id))).decode("ascii")


def code_from_redirect(url: str) -> str | None:
    """The one-time code, once the sign-in window lands on the redirect URL.

    Raises PSNError if Sony redirected back with an error instead.
    """
    if not url or not url.startswith(REDIRECT_URI):
        return None
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    if "error" in q:
        desc = q.get("error_description", q["error"])[0]
        raise PSNError(f"Sony didn't complete the sign-in ({desc}).")
    return (q.get("code") or [None])[0]


def _post_token(form: dict) -> dict:
    req = urllib.request.Request(
        AUTH_BASE + "/token",
        data=urllib.parse.urlencode(form).encode(),
        headers={
            "Authorization": "Basic " + base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode(),
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "PSRelay",
        },
    )
    return _json(req)


def _json(req, attempts: int = 3) -> dict:
    """Send a request to Sony; network failures are retried on a fresh connection.

    Some networks stall a share of new connections to Sony's servers (seen in
    a user's logs), so one failure isn't final. Every failure is logged with
    its real cause for the diagnostics report."""
    from .applog import log

    last: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=12) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                body = json.loads(e.read().decode("utf-8"))
                detail = body.get("error_description") or body.get("error") or ""
            except Exception:
                detail = ""
            log.warning("Sony %s answered HTTP %s %s", urllib.parse.urlparse(req.full_url).hostname, e.code, detail)
            # Only a refusal of the sign-in itself means signing in again helps.
            if e.code >= 500 or e.code == 429:
                if attempt < attempts and e.code != 429:
                    last = e
                    time.sleep(1.0 * attempt)
                    continue
                raise PSNError(f"Sony's servers are busy or down right now ({e.code}). Try again in a few minutes.", transient=True) from e
            if e.code in (400, 401, 403) and req.full_url.startswith(AUTH_BASE):
                raise PSNError(f"Sony refused the sign-in ({e.code}{': ' + detail if detail else ''}). Try signing in again.") from e
            raise PSNError(f"Sony answered with an error ({e.code}{': ' + detail if detail else ''}). Try again; "
                           "if it keeps happening, sign in again: press Up on home, then PlayStation account.") from e
        # ValueError/HTTPException: not JSON (a public Wi-Fi's own page), or cut short.
        except (OSError, ValueError, http.client.HTTPException) as e:
            last = e
            reason = getattr(e, "reason", e)
            log.warning("Request to %s failed (attempt %d/%d): %s", urllib.parse.urlparse(req.full_url).hostname, attempt, attempts, reason)
            if attempt < attempts:
                time.sleep(1.0 * attempt)
    reason = getattr(last, "reason", last)
    raise PSNError(f"Couldn't reach Sony's servers after {attempts} tries ({reason}). Check your internet connection. If it works, "
                   "the route to Sony may be blocked or very slow: a diagnostics report (Settings → PSRelay) shows which.",
                   transient=True) from last


def exchange_code(code: str) -> dict:
    return _post_token({"grant_type": "authorization_code", "code": code, "scope": SCOPE, "redirect_uri": REDIRECT_URI})


def refresh(refresh_token: str) -> dict:
    return _post_token({"grant_type": "refresh_token", "refresh_token": refresh_token, "scope": SCOPE, "redirect_uri": REDIRECT_URI})


def token_info(access_token: str) -> dict:
    req = urllib.request.Request(
        f"{AUTH_BASE}/token/{urllib.parse.quote(access_token)}",
        headers={
            "Authorization": "Basic " + base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode(),
            "User-Agent": "PSRelay",
        },
    )
    return _json(req)


def account_from_code(code: str, duid: str = "") -> Account:
    tok = exchange_code(code)
    access = tok.get("access_token")
    if not access:
        raise PSNError("Sony didn't return a sign-in token. Try again.")
    info = token_info(access)
    user_id = info.get("user_id")
    if not user_id:
        raise PSNError("Sony didn't return your account number. Try again.")
    return Account(
        online_id=str(info.get("online_id") or "PSN account"),
        account_id=account_id_from_user_id(user_id),
        user_id=str(user_id),
        refresh_token=str(tok.get("refresh_token") or ""),
        signed_in_at=time.time(),
        auth_token=str(access),
        expires_at=time.time() + int(tok.get("expires_in") or 0),
        duid=duid,
    )


# ---- consoles on the account (chiaki-ng lib/src/remote/holepunch.c) --------
DEVICE_LIST_URL = (
    "https://web.np.playstation.com/api/cloudAssistedNavigation/v2/users/me/clients"
    "?platform=PS5&includeFields=device&limit=10&offset=0"
)


def parse_device_list(data: dict) -> list[dict]:
    """[{duid, name, remote_play}] as chiaki_holepunch_list_devices reads it."""
    out = []
    for c in data.get("clients") or []:
        dev = c.get("device") or {}
        if not isinstance(c.get("duid"), str) or not isinstance(dev.get("name"), str):
            continue
        feats = dev.get("enabledFeatures") or []
        out.append({"duid": c["duid"], "name": dev["name"], "remote_play": "remotePlay" in feats})
    return out


def list_consoles(access_token: str) -> list[dict]:
    req = urllib.request.Request(DEVICE_LIST_URL, headers={
        "Authorization": f"Bearer {access_token}",
        "Accept-Language": "jp",  # chiaki-ng sends this too
        "User-Agent": "PSRelay",
    })
    return parse_device_list(_json(req))


_REFRESH_LOCK = threading.Lock()
_sign_outs = 0  # a refresh begun before a sign-out mustn't save the account back


def ensure_fresh(acc: Account, margin_s: float = 120) -> Account:
    """Refresh the access token if it expires within `margin_s`; saves the result.

    One refresh at a time: a reconnect (watchdog thread) and the UI can both
    ask, and Sony may replace the refresh token on each use."""
    before = _sign_outs  # read before the wait: signing out during it counts too
    with _REFRESH_LOCK:
        renewed = _renew_if_needed(acc, margin_s)
        if before != _sign_outs:
            raise PSNError("You signed out of PSN.")
        if renewed:
            save(acc)
        return acc


def _renew_if_needed(acc: Account, margin_s: float) -> bool:
    if acc.auth_token and acc.expires_at - margin_s > time.time():
        return False
    if not acc.refresh_token:
        raise PSNError("Your PSN sign-in has expired. Sign in again: press Up on home, then PlayStation account.")
    tok = refresh(acc.refresh_token)
    acc.auth_token = str(tok.get("access_token") or "")
    acc.refresh_token = str(tok.get("refresh_token") or acc.refresh_token)
    acc.expires_at = time.time() + int(tok.get("expires_in") or 0)
    if not acc.auth_token:
        raise PSNError("Your PSN sign-in has expired. Sign in again: press Up on home, then PlayStation account.")
    return True


# ---- storage (encrypted with DPAPI on Windows) -----------------------------
def _path() -> Path:
    return app_dir() / "psn-account.bin"


def save(acc: Account, path: Path | None = None) -> None:
    from . import secrets

    secrets.save_token(json.dumps(asdict(acc)), path or _path())


def load(path: Path | None = None) -> Account | None:
    from . import secrets

    raw = secrets.load_token(path or _path())
    if not raw:
        return None
    try:
        return Account(**json.loads(raw))
    except (ValueError, TypeError):
        return None


def sign_out(path: Path | None = None) -> None:
    global _sign_outs
    from . import secrets

    _sign_outs += 1
    secrets.clear_token(path or _path())
