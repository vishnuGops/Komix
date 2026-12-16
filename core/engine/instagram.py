"""Keeps the Instagram access token on this PC, encrypted for this Windows user."""
import ctypes
import getpass
import json
import msvcrt
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from ctypes import wintypes
from pathlib import Path

from project import ComixError

# "Instagram API with Unified Login". Its tokens do not work on graph.instagram.com.
API = "https://graph.facebook.com"
STORE = Path(os.environ["LOCALAPPDATA"]) / "Comix" / "instagram.bin"
DAY = 86400


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]


def dpapi(name, data):
    """Windows encryption tied to this user's sign-in: CryptProtectData or CryptUnprotectData."""
    src, out = Blob(len(data), ctypes.create_string_buffer(data, len(data))), Blob()
    if not getattr(ctypes.windll.crypt32, name)(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(out)):
        raise ComixError("Windows could not encrypt or read the saved token. Run `comix instagram connect` again.")
    try:
        return ctypes.string_at(out.data, out.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(out.data, ctypes.c_void_p))


def save(token):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".tmp")
    tmp.write_bytes(dpapi("CryptProtectData", token.encode()))
    tmp.replace(STORE)


def load():
    if not STORE.exists():
        raise ComixError("Instagram is not connected. Run `comix instagram connect`.")
    return dpapi("CryptUnprotectData", STORE.read_bytes()).decode()


def call(path, token, post=False, **params):
    # The token goes in a header, so it cannot show up in an error message that quotes the address.
    data = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{API}/{path}" if post else f"{API}/{path}?{data}", data=data.encode() if post else None,
                                 headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            why = json.load(e)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            why = f"HTTP {e.code}"
        raise ComixError(f"Instagram refused: {why.replace(token, '[token]')}") from None
    except OSError:
        raise ComixError("Could not reach Instagram. Check the internet connection.") from None


def verify(token):
    """Read-only: whose account this is, whether the token may publish, and when it expires (0 = never, None = unknown)."""
    found = call("me/assigned_instagram_accounts", token, fields="id,username").get("data", [])
    if len(found) != 1:
        names = ", ".join("@" + a.get("username", a["id"]) for a in found) or "none"
        raise ComixError(f"The token must cover exactly one Instagram account. It covers: {names}")
    me = found[0]
    call(f"{me['id']}/content_publishing_limit", token, fields="quota_usage")
    try:
        me["expires"] = call("debug_token", token, input_token=token)["data"].get("expires_at")
    except ComixError:
        me["expires"] = None
    return me


def describe(me):
    if me["expires"] is None:
        life = "expiry unknown"
    elif me["expires"] == 0:
        life = "does not expire"
    else:
        life = f"{(me['expires'] - time.time()) / DAY:.0f} days left"
    return f"Connected to @{me.get('username', me['id'])}. The token can publish ({life})."


def connect():
    # isatty() is also true for an empty NUL input, where getpass would wait forever.
    console = wintypes.HANDLE(msvcrt.get_osfhandle(sys.stdin.fileno()))
    if not ctypes.windll.kernel32.GetConsoleMode(console, ctypes.byref(wintypes.DWORD())):
        raise ComixError("Run this in your own PowerShell window, so the token stays hidden.")
    token = getpass.getpass("Paste the access token (nothing will show), then press Enter: ").strip()
    if not token or not token.isascii() or any(c.isspace() for c in token):
        raise ComixError("That does not look like a token. Copy it again and retry.")
    me = verify(token)
    save(token)
    print(f"{describe(me)}\nSaved encrypted in {STORE}")


def status():
    print(describe(verify(load())))


def disconnect():
    STORE.unlink(missing_ok=True)
    print("The token is deleted from this PC. To cancel it at Meta too, remove it in the app dashboard.")
