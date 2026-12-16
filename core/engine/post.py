"""Posts an exported, approved comic to Instagram as a carousel.

Instagram only takes images from a public address, so while posting, Tailscale Funnel shares the slides,
and nothing else, under a random path. It stops when posting ends, also after an error.
"""
import contextlib
import datetime
import hashlib
import http.server
import io
import json
import re
import secrets
import socket
import ssl
import subprocess
import threading
import time
import urllib.request

from PIL import Image

import instagram as ig
from project import STORIES, ComixError, Episode

# 443 is already used by `tailscale serve` for the owner's own Forge, which must stay private.
FUNNEL_PORT = 8443
WAITS = [3, 5, 10, 20, 30, 60, 60, 60]


class Bundle:
    """The exact files that would be posted. `code` changes if any slide or text does."""

    def __init__(self, story, episode):
        ep = Episode(story, episode)
        folder = ep.out / "instagram"
        self.slides = [(p.name, p.read_bytes()) for p in sorted(folder.glob("*.jpg"))]
        if not self.slides:
            raise ComixError(f"Nothing exported yet. Run `comix export {story} {episode}`.")
        self.folder = folder
        self.caption = (folder / "caption.txt").read_text(encoding="utf-8").strip()
        lines = (folder / "alt-text.txt").read_text(encoding="utf-8").splitlines()
        self.alts = [line.partition(": ")[2].strip() for line in lines]
        self.ai_label = ep.cfg["post"]["ai_label"]
        self.record = STORIES / story / "posts" / f"{episode}.json"
        self.check()
        h = hashlib.sha256(json.dumps([self.caption, self.alts, self.ai_label]).encode())
        for _, data in self.slides:
            h.update(hashlib.sha256(data).digest())
        self.code = h.hexdigest()[:12]

    def check(self):
        bad = []
        if not 2 <= len(self.slides) <= 20:
            bad.append(f"{len(self.slides)} slides; Instagram takes 2 to 20")
        if len(self.alts) != len(self.slides):
            bad.append(f"{len(self.alts)} alt texts for {len(self.slides)} slides")
        sizes = set()
        for name, data in self.slides:
            im = Image.open(io.BytesIO(data))
            sizes.add(im.size)
            w, h = im.size
            if im.format != "JPEG" or im.mode != "RGB" or len(data) > 8_000_000:
                bad.append(f"{name} is not an RGB JPEG under 8 MB")
            if not (320 <= w <= 1440 and 0.8 <= w / h <= 1.91):
                bad.append(f"{name} is {w}x{h}; Instagram needs 4:5 to 1.91:1, 320 to 1440 wide")
        if len(sizes) > 1:
            bad.append("the slides are different sizes, so Instagram would crop some")
        if not self.caption or len(self.caption) > 2200:
            bad.append(f"the caption has {len(self.caption)} characters; it needs 1 to 2200")
        if len(re.findall(r"#\w", self.caption)) > 30 or len(re.findall(r"@\w", self.caption)) > 20:
            bad.append("the caption has more than 30 hashtags or 20 mentions")
        bad += [f"the alt text of slide {n} is empty or over 1000 characters" for n, t in enumerate(self.alts, 1) if not 0 < len(t) <= 1000]
        if bad:
            raise ComixError("Not ready to post:\n  " + "\n  ".join(bad))

    def load(self):
        return json.loads(self.record.read_text(encoding="utf-8")) if self.record.exists() else {}

    def save(self, **values):
        self.record.parent.mkdir(exist_ok=True)
        tmp = self.record.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.load() | values, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.record)


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def review(story, episode):
    b = Bundle(story, episode)
    state = b.load()
    print(f"{len(b.slides)} slides in {b.folder}\nAI label: {'on' if b.ai_label else 'off'}\nApproval code: {b.code}\n\n{b.caption}\n")
    if state.get("posted"):
        print(f"Already posted: {state.get('permalink') or state['media_id']}")
    else:
        print("Approved." if state.get("approved") == b.code else "Not approved yet.")


def approve(story, episode, code):
    b = Bundle(story, episode)
    if code != b.code:
        raise ComixError(f"This comic is now {b.code}, not {code}. It changed since it was reviewed, so it needs a new review.")
    b.save(approved=b.code, approved_at=now())
    print(f"Approved {story} {episode} ({b.code}).")


@contextlib.contextmanager
def served(b):
    """Serves only the slides, from memory, on this PC. Yields the port and the path prefix."""
    prefix = "/" + secrets.token_urlsafe(24) + "/"
    files = {prefix + name: data for name, data in b.slides}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self, body=True):
            data = files.get(self.path.partition("?")[0])
            self.send_response(200 if data else 404)
            self.send_header("Content-Type", "image/jpeg" if data else "text/plain")
            self.send_header("Content-Length", str(len(data or b"")))
            self.end_headers()
            if body and data:
                self.wfile.write(data)

        def do_HEAD(self):
            self.do_GET(body=False)

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server.server_port, prefix
    finally:
        server.shutdown()
        server.server_close()


def tailscale(*args):
    r = subprocess.run(["tailscale", *args], capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise ComixError(f"Tailscale: {(r.stderr or r.stdout).strip()}")
    return r.stdout


def funnel_open():
    state = json.loads(tailscale("serve", "status", "--json") or "{}")
    configs = [state, *(state.get("Foreground") or {}).values()]
    return any(str(FUNNEL_PORT) in (c.get("TCP") or {}) for c in configs)


def public_get(host, path):
    """Fetch over the open internet. This PC's own DNS would take the private Tailscale route instead."""
    with urllib.request.urlopen(f"https://dns.google/resolve?name={host}&type=A", timeout=15) as r:
        ips = [a["data"] for a in json.load(r).get("Answer", []) if a["type"] == 1]
    if not ips:
        raise OSError("not in public DNS yet")
    with socket.create_connection((ips[0], FUNNEL_PORT), timeout=15) as raw, \
            ssl.create_default_context().wrap_socket(raw, server_hostname=host) as s:
        s.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}:{FUNNEL_PORT}\r\nConnection: close\r\n\r\n".encode())
        head, _, body = b"".join(iter(lambda: s.recv(65536), b"")).partition(b"\r\n\r\n")
    if b" 200 " not in head.split(b"\r\n")[0]:
        raise OSError(head.split(b"\r\n")[0].decode(errors="replace"))
    return body


@contextlib.contextmanager
def public(b):
    """Yields the public address of the slides."""
    if funnel_open():
        raise ComixError(f"Tailscale port {FUNNEL_PORT} is already in use. Check `tailscale serve status`.")
    host = json.loads(tailscale("status", "--json"))["Self"]["DNSName"].rstrip(".")
    with served(b) as (port, prefix):
        # Without --bg the share belongs to this process and ends with it.
        p = subprocess.Popen(["tailscale", "funnel", "--yes", f"--https={FUNNEL_PORT}", f"http://127.0.0.1:{port}"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        output = []
        threading.Thread(target=lambda: output.extend(p.stdout), daemon=True).start()
        try:
            name, data = b.slides[0]
            deadline, why = time.time() + 600, ""
            while True:
                if p.poll() is not None:
                    raise ComixError("Tailscale Funnel did not start: " + "".join(output).strip())
                try:
                    if public_get(host, prefix + name) == data:
                        break
                    why = "the wrong content came back"
                except OSError as e:
                    why = str(e)
                if time.time() > deadline:
                    raise ComixError(f"The slides did not become reachable from the internet: {why}. {''.join(output).strip()}")
                time.sleep(5)
            yield f"https://{host}:{FUNNEL_PORT}{prefix}"
        finally:
            p.terminate()
            p.wait(15)
            for _ in range(10):
                if not funnel_open():
                    print("The slides are offline again.")
                    break
                time.sleep(1)
            else:
                print(f"WARNING: the share is still open. Run: tailscale funnel --https={FUNNEL_PORT} off")


def wait_finished(container, token):
    for wait in WAITS:
        s = ig.call(container, token, fields="status_code,status")
        if s.get("status_code") == "FINISHED":
            return
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise ComixError(f"Instagram could not process the upload: {s.get('status')}")
        time.sleep(wait)
    raise ComixError("Instagram is still processing after four minutes. Nothing was posted.")


def finish(b, token, media_id):
    try:
        link = ig.call(media_id, token, fields="permalink").get("permalink") if media_id else None
    except ComixError:
        link = None
    b.save(posted=now(), media_id=media_id, permalink=link)
    print(f"Posted: {link or 'open your Instagram profile to see it'}")


def post(story, episode, live=False):
    b = Bundle(story, episode)
    state = b.load()
    if state.get("posted"):
        raise ComixError(f"Already posted on {state['posted']}: {state.get('permalink')}")
    approved = state.get("approved") == b.code
    if live and not approved:
        raise ComixError("Not approved, or changed since it was approved. Run `comix review` and ask the owner.")
    token = ig.load()
    me = ig.verify(token)
    if not live:
        with served(b) as (port, prefix):
            for name, data in b.slides:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}{prefix}{name}", timeout=10) as r:
                    if r.read() != data:
                        raise ComixError(f"{name} was not served correctly")
        if funnel_open():
            raise ComixError(f"Tailscale port {FUNNEL_PORT} is already in use.")
        print(f"Practice run passed: {len(b.slides)} slides would go to @{me['username']}. Nothing was shared or posted.")
        print(f"Approved: {'yes' if approved else 'no'} ({b.code})")
        return
    if pending := state.get("publishing"):
        # An earlier run stopped after asking Instagram to publish. Find out what happened; never guess.
        status = ig.call(pending, token, fields="status_code").get("status_code")
        if status == "PUBLISHED":
            return finish(b, token, None)
        if status not in ("ERROR", "EXPIRED"):
            raise ComixError(f"An earlier attempt may have gone through (status {status}). Check the Instagram profile. "
                             f"If it is not there, remove \"publishing\" from {b.record} and retry.")
    print(f"Posting {len(b.slides)} slides to @{me['username']}...", flush=True)
    with public(b) as base:
        children = []
        for (name, _), alt in zip(b.slides, b.alts):
            children.append(ig.call(f"{me['id']}/media", token, post=True, image_url=base + name, is_carousel_item="true", alt_text=alt)["id"])
            print(f"  {name} sent", flush=True)
        for c in children:
            wait_finished(c, token)
        extra = {"is_ai_generated": "true"} if b.ai_label else {}
        carousel = ig.call(f"{me['id']}/media", token, post=True, media_type="CAROUSEL", children=",".join(children), caption=b.caption, **extra)["id"]
        wait_finished(carousel, token)
        b.save(publishing=carousel)
        media_id = ig.call(f"{me['id']}/media_publish", token, post=True, creation_id=carousel)["id"]
        finish(b, token, media_id)
