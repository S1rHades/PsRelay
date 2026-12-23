"""v2.3: the home screen's game row: your games, their art and stats.

Where the list comes from:
- PSN's trophy list for the signed-in account: every game played on it, most
  recently active first, with its art and trophy progress. Tested on the
  user's account (11 Dec): PSRelay's Remote Play sign-in may read trophies,
  but Sony refuses it the play-history list (403, "insufficient scope"), so
  there's no time played. It's account-wide: PSN can't say which console has
  which game installed, so a deleted game can still show (Options says so).
- Without PSN (or while Sony's list is unavailable): games PSRelay saw running
  on each console. The console's discovery reply names the running game
  (running-app-titleid / running-app-name).

Everything is cached on disk, so the row draws at once from the last good
list and refreshes behind it. Nothing here runs during a stream (app.py only
calls it from the home screen). Art is fetched small (Sony's image server
resizes) and handed to the page as data: URLs; the blurred background is made
in the page from a tiny image (no live full-screen blur on a weak GPU).
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .config import app_dir

API = "https://m.np.playstation.com/api"
TITLES_URL = API + "/trophy/v1/users/me/trophyTitles?limit={limit}&offset=0"
EARNED_URL = API + "/trophy/v1/users/me/npCommunicationIds/{cid}/trophyGroups/all/trophies?npServiceName={svc}"
TROPHY_NAMES_URL = API + "/trophy/v1/npCommunicationIds/{cid}/trophyGroups/all/trophies?npServiceName={svc}"

ROW_GAMES = 8  # Hick's law: a short row, then "All games"
STALE_S = 15 * 60
ART_CACHE_MAX = 50 * 1024 * 1024


class LibraryError(Exception):
    """A message that can be shown as-is. .scope is True when PSN refused this
    sign-in's token for the game list (it can't read it, not a network problem)."""

    def __init__(self, msg: str, scope: bool = False):
        super().__init__(msg)
        self.scope = scope


def _dir() -> Path:
    d = app_dir() / "library"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---- parsing ------------------------------------------------------------------
def parse_titles(data: dict) -> list[dict]:
    """PSN's trophy list, as the row needs it: console games only (PS5 and
    PS4: what a PS5 plays), most recently active first."""
    out = []
    for t in (data or {}).get("trophyTitles") or []:
        if not isinstance(t, dict) or not t.get("npCommunicationId") or not t.get("trophyTitleName") or t.get("hiddenFlag"):
            continue
        plats = [p.strip() for p in str(t.get("trophyTitlePlatform") or "").split(",")]
        plat = "PS5" if "PS5" in plats else "PS4" if "PS4" in plats else ""
        if not plat:
            continue
        earned = t.get("earnedTrophies") or {}
        out.append({
            "id": str(t["npCommunicationId"]),
            "name": str(t["trophyTitleName"]),
            "platform": plat,
            "svc": str(t.get("npServiceName") or ("trophy2" if plat == "PS5" else "trophy")),
            "progress": int(t.get("progress") or 0),
            "earned": sum(int(v or 0) for v in earned.values()) if isinstance(earned, dict) else 0,
            "last_played": str(t.get("lastUpdatedDateTime") or ""),
            "icon_url": str(t.get("trophyTitleIconUrl") or ""),
        })
    out.sort(key=lambda g: g["last_played"], reverse=True)
    return out


def latest_trophy(earned: dict, names: dict) -> str:
    """The name of the most recently earned trophy ("" if none)."""
    got = [t for t in (earned or {}).get("trophies") or [] if t.get("earned") and t.get("earnedDateTime")]
    if not got:
        return ""
    last = max(got, key=lambda t: t["earnedDateTime"])
    for t in (names or {}).get("trophies") or []:
        if t.get("trophyId") == last.get("trophyId"):
            return str(t.get("trophyName") or "")
    return ""


def norm(name: str) -> str:
    """Names compared loosely (the console's running-app name vs PSN's)."""
    return re.sub(r"[^a-z0-9]+", "", str(name or "").lower().replace("™", "").replace("®", ""))


def order_row(games: list[dict], pinned: list[str], hidden: list[str]) -> list[dict]:
    """Pinned first (in pin order), then newest first; hidden ones left out."""
    by = {g["id"]: g for g in games if g["id"] not in hidden}
    first = [by[i] for i in pinned if i in by]
    return first + [g for g in games if g["id"] in by and g["id"] not in pinned]


def home_position(games: list[dict], game_id: str) -> int | None:
    """Where the game probably sits on the console's own home row, counting
    from 0: the console lists recently played games newest first, and PSN's
    list is in the same order (by last activity), so it's a good guess.
    Pinning in PSRelay doesn't move it on the console, so this uses PSN's
    order. None when it's too far back to find by pressing Right."""
    ids = [g["id"] for g in sorted(games, key=lambda g: g.get("last_played", ""), reverse=True)]
    if game_id not in ids:
        return None
    i = ids.index(game_id)
    return i if i < ROW_GAMES else None


# ---- network -------------------------------------------------------------------
def _get(url: str, token: str, timeout: float = 10) -> dict:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "User-Agent": "PSRelay",
                                               "Accept-Language": "en-US", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise LibraryError("PSN didn't let this sign-in read your game list.", scope=True) from e
        raise LibraryError(f"PSN answered with an error ({e.code}).") from e
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise LibraryError(f"Couldn't reach PSN ({getattr(e, 'reason', e)}).") from e


def _get_bytes(url: str, timeout: float = 10) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "PSRelay"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(3 * 1024 * 1024)




# ---- the cache -----------------------------------------------------------------
class Library:
    """The cached list, art and stats; refreshed in the background."""

    def __init__(self, root: Path | None = None, fetch=_get, fetch_bytes=_get_bytes):
        self.root = root or _dir()
        (self.root / "art").mkdir(parents=True, exist_ok=True)
        self._fetch, self._fetch_bytes = fetch, fetch_bytes
        self._lock = threading.Lock()
        self._busy = False
        self._account = 0  # bumped by forget_account()
        self.data = self._load("games.json", {"games": [], "updated": 0, "error": "", "scope": False})
        self.seen = self._load("seen.json", {})  # {console name: {titleId: {name, last_seen}}}
        self.prefs = self._load("prefs.json", {"pinned": [], "hidden": [], "trophies": {}})

    # files
    def _load(self, name: str, default):
        try:
            v = json.loads((self.root / name).read_text("utf-8"))
            return v if isinstance(v, type(default)) else default
        except Exception:
            return default

    def _save(self, name: str, value) -> None:
        p = self.root / name
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(value), "utf-8")
        tmp.replace(p)

    # art
    def _art_path(self, url: str) -> Path:
        return self.root / "art" / (hashlib.sha1(url.encode()).hexdigest()[:20] + ".jpg")

    def art(self, url: str, download: bool = True) -> str:
        """A data: URL for the image, from disk or downloaded once ("" if none).
        Trophy-list icons are already small (a few hundred pixels)."""
        if not url or not url.startswith("https://"):
            return ""
        src = url
        p = self._art_path(src)
        if not p.is_file():
            if not download:
                return ""
            try:
                b = self._fetch_bytes(src)
            except Exception:
                return ""
            if not b:
                return ""
            p.write_bytes(b)
            self._trim_art()
        b = p.read_bytes()
        kind = "png" if b[:4] == b"\x89PNG" else "webp" if b[8:12] == b"WEBP" else "jpeg"
        return f"data:image/{kind};base64," + base64.b64encode(b).decode("ascii")

    def _trim_art(self) -> None:
        files = sorted((self.root / "art").glob("*.jpg"), key=lambda f: f.stat().st_mtime)
        total = sum(f.stat().st_size for f in files)
        while files and total > ART_CACHE_MAX:
            f = files.pop(0)
            total -= f.stat().st_size
            f.unlink(missing_ok=True)

    # games seen running (discovery), per console
    def note_running(self, console: str, title_id: str, name: str) -> None:
        if not console or not title_id or not name:
            return
        with self._lock:
            c = self.seen.setdefault(console, {})
            old = c.get(title_id) or {}
            if old.get("name") == name and 0 <= time.time() - old.get("last_seen", 0) < 60:
                return  # every look at the network finds it again: once a minute is enough
            c[title_id] = {"name": name, "last_seen": time.time()}
            self._save("seen.json", self.seen)

    def rename(self, old: str, new: str) -> None:
        """A renamed console keeps the games seen running on it."""
        with self._lock:
            if old in self.seen and old != new:
                self.seen[new] = self.seen.pop(old)
                self._save("seen.json", self.seen)

    # row prefs
    def pin(self, game_id: str) -> None:
        p = self.prefs["pinned"]
        if game_id in p:
            p.remove(game_id)
        p.insert(0, game_id)
        if game_id in self.prefs["hidden"]:
            self.prefs["hidden"].remove(game_id)
        self._save("prefs.json", self.prefs)

    def hide(self, game_id: str) -> None:
        if game_id not in self.prefs["hidden"]:
            self.prefs["hidden"].append(game_id)
        if game_id in self.prefs["pinned"]:
            self.prefs["pinned"].remove(game_id)
        self._save("prefs.json", self.prefs)

    def unhide_all(self) -> None:
        self.prefs["hidden"] = []
        self._save("prefs.json", self.prefs)

    # refresh from PSN
    def stale(self) -> bool:
        return time.time() - float(self.data.get("updated") or 0) > STALE_S

    def refresh(self, token: str) -> None:
        """Fetch the list. Keeps the last good list when PSN fails (Sony has
        wiped accounts' play history for days before)."""
        with self._lock:
            if self._busy:
                return
            self._busy = True
            account = self._account
        try:
            games = parse_titles(self._fetch(TITLES_URL.format(limit=100), token))
            if account != self._account:
                return  # signed out meanwhile
            self.data = {"games": games, "updated": time.time(), "error": "", "scope": False}
        except LibraryError as e:
            self.data = {**self.data, "error": str(e), "scope": e.scope, "tried": time.time()}
        finally:
            self._save("games.json", self.data)
            self._busy = False

    def forget_account(self) -> None:
        """Signed out, or signed in again: that account's games and trophies
        go (they stayed on the row). Games seen running here stay."""
        self._account += 1
        self.data = {"games": [], "updated": 0, "error": "", "scope": False}
        self._save("games.json", self.data)
        self.prefs["trophies"] = {}
        self._save("prefs.json", self.prefs)

    def game(self, game_id: str) -> dict | None:
        return next((g for g in self.data.get("games") or [] if g["id"] == game_id), None)

    def trophy_detail(self, game_id: str, token: str) -> dict:
        """The latest trophy's name for one game (cached; fetched again when
        the game's trophy count changes)."""
        g = self.game(game_id)
        if not g:
            return {"latest": ""}
        t = (self.prefs.get("trophies") or {}).get(game_id) or {}
        if g.get("earned") and t.get("earned") != g["earned"]:
            try:
                earned = self._fetch(EARNED_URL.format(cid=game_id, svc=g["svc"]), token)
                names = self._fetch(TROPHY_NAMES_URL.format(cid=game_id, svc=g["svc"]), token)
                t = {"latest": latest_trophy(earned, names), "earned": g["earned"]}
                self.prefs.setdefault("trophies", {})[game_id] = t
                self._save("prefs.json", self.prefs)
            except LibraryError:
                pass
        return {"latest": t.get("latest", "")}

    # what the page shows
    def row(self, console: str, signed_in: bool, with_art: bool = True) -> dict:
        """The row for one console: PSN's list when there is one, otherwise
        the games seen running on that console."""
        games = self.data.get("games") or []
        seen = self.seen.get(console) or {}
        seen_names = {norm(v.get("name")) for v in seen.values()}
        tro = self.prefs.get("trophies") or {}
        if games:
            ordered = order_row(games, self.prefs["pinned"], self.prefs["hidden"])
            out = []
            for i, g in enumerate(ordered):
                out.append({"id": g["id"], "name": g["name"], "platform": g["platform"], "played_s": None,
                            "last_played": g["last_played"], "pinned": g["id"] in self.prefs["pinned"],
                            "seen_here": norm(g["name"]) in seen_names, "progress": g["progress"],
                            "latest": (tro.get(g["id"]) or {}).get("latest", ""), "home_pos": home_position(games, g["id"]),
                            # art for the row's tiles; All games asks for the rest
                            "icon": self.art(g["icon_url"], download=with_art) if i < ROW_GAMES + 4 else ""})
            source = "psn"
        else:
            seen_list = sorted(seen.items(), key=lambda kv: kv[1].get("last_seen", 0), reverse=True)
            out = [{"id": tid, "name": v["name"], "platform": "PS5" if tid.startswith("PPSA") else "PS4", "played_s": None,
                    "last_played": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(v.get("last_seen", 0))), "pinned": False,
                    "seen_here": True, "progress": None, "latest": "", "home_pos": k if k < ROW_GAMES else None, "icon": ""}
                   for k, (tid, v) in enumerate(seen_list) if tid not in self.prefs["hidden"]]
            source = "seen" if out else "none"
        return {"source": source, "signed_in": signed_in, "games": out, "updated": self.data.get("updated") or 0,
                "error": self.data.get("error", ""), "scope": bool(self.data.get("scope")), "hidden": len(self.prefs["hidden"])}
