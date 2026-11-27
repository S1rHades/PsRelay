"""Small secret store for the optional GitHub token (needed only while the
repository is private).

On Windows the token is encrypted with DPAPI (CryptProtectData), which ties it
to your Windows user account: copying the file to another PC or user is
useless. On other platforms (tests, development) it is only obfuscated.
"""

from __future__ import annotations

import base64
import sys
from pathlib import Path

from .config import app_dir


def _path() -> Path:
    return app_dir() / "github-token.bin"


def _dpapi(data: bytes, protect: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    blob_in = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = BLOB()
    crypt32 = ctypes.windll.crypt32
    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    if protect:
        ok = fn(ctypes.byref(blob_in), "PSRelay", None, None, None, 0x1, ctypes.byref(blob_out))
    else:
        ok = fn(ctypes.byref(blob_in), None, None, None, None, 0x1, ctypes.byref(blob_out))
    if not ok:
        raise OSError("Windows couldn't encrypt/decrypt the token")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob_out.pbData)


def save_token(token: str, path: Path | None = None) -> None:
    path = path or _path()
    raw = token.strip().encode("utf-8")
    data = _dpapi(raw, True) if sys.platform == "win32" else base64.b64encode(raw)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def load_token(path: Path | None = None) -> str:
    path = path or _path()
    try:
        data = path.read_bytes()
    except OSError:
        return ""
    try:
        raw = _dpapi(data, False) if sys.platform == "win32" else base64.b64decode(data)
        return raw.decode("utf-8").strip()
    except Exception:
        return ""


def clear_token(path: Path | None = None) -> None:
    try:
        (path or _path()).unlink()
    except OSError:
        pass


def read_clipboard_text() -> str:
    """Windows clipboard text, so a long token can be pasted without typing it."""
    if sys.platform != "win32":
        return ""
    import ctypes

    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    user32.GetClipboardData.restype = ctypes.c_void_p
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    if not user32.OpenClipboard(None):
        return ""
    try:
        handle = user32.GetClipboardData(13)  # CF_UNICODETEXT
        if not handle:
            return ""
        ptr = kernel32.GlobalLock(handle)
        try:
            return ctypes.wstring_at(ptr) if ptr else ""
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()
