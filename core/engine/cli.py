"""comix: make story comics for Instagram. Run `comix --help`."""
import argparse
import json
import re
import shutil
import sys
import webbrowser

import catalogue
import forge
import instagram as ig
import lettering
import post as poster
from project import CORE, STORIES, ComixError, Episode, read_toml

TEMPLATE = STORIES / "_template"


def need_name(value):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", value):
        raise ComixError(f"'{value}': use lowercase letters, numbers and dashes")


def fill(path, **values):
    text = path.read_text(encoding="utf-8")
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    path.write_text(text, encoding="utf-8")


def new(a):
    need_name(a.story)
    dest = STORIES / a.story
    if dest.exists():
        raise ComixError(f"{dest} already exists")
    title = (a.title or a.story.replace("-", " ").title()).replace('"', "'").replace("\\", "/")
    shutil.copytree(TEMPLATE, dest, ignore=shutil.ignore_patterns("output"))
    for f in [*dest.glob("*.md"), *dest.glob("*.toml"), *dest.glob("scripts/*.toml")]:
        fill(f, title=title, episode="ep01")
    print(f"Created {dest}\nNext: fill in story.md, characters.toml and locations.toml, then scripts/ep01.toml")


def episode(a):
    need_name(a.episode)
    if not (STORIES / a.story).is_dir():
        raise ComixError(f"No story '{a.story}'")
    dest = STORIES / a.story / "scripts" / f"{a.episode}.toml"
    if dest.exists():
        raise ComixError(f"{dest} already exists")
    shutil.copyfile(TEMPLATE / "scripts/ep01.toml", dest)
    fill(dest, title=a.story.replace("-", " ").title(), episode=a.episode)
    print(f"Created {dest}")


def check(a):
    ep = Episode(a.story, a.episode)
    forge.check_models(ep)
    print(f"OK: {len(ep.pages)} pages, {len(ep.panels())} panels, {ep.size[0]}x{ep.size[1]}")
    if a.prompts:
        for p in ep.panels():
            print(f"\n{p['id']}: {ep.prompt(p)}")


def gen(a):
    ep = Episode(a.story, a.episode)
    s = ep.cfg["sampling"]
    ids = {p["id"] for p in ep.panels()}
    if a.panel and (bad := set(a.panel) - ids):
        raise ComixError(f"No such panel: {', '.join(sorted(bad))}. Panels: {', '.join(sorted(ids))}")
    jobs, stale = [], []
    for page in ep.pages:
        boxes = ep.boxes(page)
        for p in page["panel"]:
            if a.panel and p["id"] not in a.panel:
                continue
            for seed in a.seeds or range(s["seed"], s["seed"] + s["candidates"]):
                path = ep.out / "panels" / f"{p['id']}_s{seed}.png"
                body = forge.request_body(ep, p, boxes[p["id"]], seed)
                if path.exists() and not a.force:
                    meta = path.with_suffix(".json")
                    if not meta.exists() or json.loads(meta.read_text(encoding="utf-8")) != body:
                        stale.append(path.stem)
                    continue
                jobs.append((path, body))
    if stale:
        print(f"Kept, but the script or settings changed since: {', '.join(stale)}. Use --force to redo, or --seeds for new ones.")
    if jobs:
        forge.generate(ep, jobs)
    else:
        print("Nothing to generate.")
    if sheets := lettering.contact_sheets(ep):
        print(f"Compare candidates: {len(sheets)} contact-sheet-*.jpg in {ep.out}")


def render(a):
    ep = Episode(a.story, a.episode)
    out = ep.out / "pages"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.png"):
        old.unlink()
    for n, page in enumerate(ep.pages, 1):
        lettering.render_page(ep, page).save(out / f"{n:02}.png")
    missing = [p["id"] for p in ep.panels() if not ep.chosen(p)]
    print(f"{len(ep.pages)} pages in {out}" + (f"\nPlaceholders for: {', '.join(missing)}" if missing else ""))


def export(a):
    ep = Episode(a.story, a.episode)
    if missing := [p["id"] for p in ep.panels() if not ep.chosen(p)]:
        raise ComixError(f"No image yet for: {', '.join(missing)}")
    out = ep.out / "instagram"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.jpg"):
        old.unlink()
    for n, page in enumerate(ep.pages, 1):
        lettering.render_page(ep, page).save(out / f"{n:02}.jpg", quality=ep.cfg["export"]["quality"], subsampling=0)
    post = ep.script.get("post", {})
    tags = " ".join("#" + t.lstrip("#") for t in post.get("hashtags", []))
    caption = f"{post.get('caption', '').strip()}\n\n{tags}".strip()
    (out / "caption.txt").write_text(caption + "\n", encoding="utf-8")
    (out / "alt-text.txt").write_text("".join(f"{n:02}: {p.get('alt', '').strip()}\n" for n, p in enumerate(ep.pages, 1)), encoding="utf-8")
    if len(caption) > 2200:
        print(f"Warning: the caption is {len(caption)} characters; Instagram allows 2200")
    if noalt := [str(n) for n, p in enumerate(ep.pages, 1) if not p.get("alt")]:
        print(f"Warning: no alt text on page {', '.join(noalt)}")
    print(f"Ready to post: {out}")


def serve(a):
    cfg = read_toml(CORE / "config.toml")
    with forge.running(cfg) as p:
        print(f"Forge is at http://127.0.0.1:{cfg['forge']['port']}")
        if p:
            print("Press Ctrl+C to stop it.", flush=True)
            p.wait()


def styles(a):
    catalogue.build()
    if a.open:
        webbrowser.open(catalogue.PAGE.as_uri())


def instagram(a):
    {"connect": ig.connect, "status": ig.status, "disconnect": ig.disconnect}[a.action]()


def review(a):
    poster.review(a.story, a.episode)


def approve(a):
    poster.approve(a.story, a.episode, a.code)


def post(a):
    poster.post(a.story, a.episode, a.live)


def main():
    ap = argparse.ArgumentParser(prog="comix", description="Make story comics for Instagram.")
    sub = ap.add_subparsers(required=True, metavar="command")

    def cmd(fn, text, *names):
        c = sub.add_parser(fn.__name__, help=text, description=text)
        for n in names:
            c.add_argument(n)
        c.set_defaults(fn=fn)
        return c
    cmd(new, "create a story from the template", "story").add_argument("--title")
    cmd(episode, "add an episode (one post) to a story", "story", "episode")
    cmd(check, "check a script and its model files", "story", "episode").add_argument("--prompts", action="store_true", help="show the full prompts")
    g = cmd(gen, "generate panel images that do not exist yet", "story", "episode")
    g.add_argument("--panel", nargs="+", metavar="ID", help="only these panels")
    g.add_argument("--seeds", nargs="+", type=int, metavar="N", help="use these seeds instead of the configured ones")
    g.add_argument("--force", action="store_true", help="replace images that already exist")
    cmd(render, "draw lettered pages, with placeholders for missing images", "story", "episode")
    cmd(export, "write the final slides, caption and alt text", "story", "episode")
    cmd(styles, "list looks and lettering, and rebuild core/styles.html").add_argument("--open", action="store_true", help="open the page in the browser")
    cmd(serve, "keep Forge running between gen runs")
    cmd(review, "check an exported comic and show its approval code", "story", "episode")
    cmd(approve, "record the owner's approval of exactly this version", "story", "episode", "code")
    cmd(post, "practise posting; with --live, really post", "story", "episode").add_argument("--live", action="store_true", help="post to Instagram")
    cmd(instagram, "connect your Instagram account, or check the connection").add_argument("action", choices=["connect", "status", "disconnect"])
    a = ap.parse_args()
    try:
        a.fn(a)
    except ComixError as e:
        sys.exit(f"Error: {e}")
    except KeyboardInterrupt:
        sys.exit("Stopped.")


if __name__ == "__main__":
    main()
