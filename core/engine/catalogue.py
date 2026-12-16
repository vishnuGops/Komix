"""Build core/styles.html, the page for choosing looks, lettering, fonts and layouts."""
import json
import tomllib
from html import escape

from PIL import Image

import lettering
from project import CORE, PRESETS, ComixError, merge, read_toml

PAGE = CORE / "styles.html"
ROLES = {"title_font": "Titles", "font": "Speech", "caption_font": "Captions", "sfx_font": "Sound effects"}
TRY = {"speech": "You said nobody lived here.", "captions": "It was raining the night she came back.", "sound effects": "KRAKOOM!",
       "titles": "The Last Lighthouse", "italics": "You said nobody lived here."}
KINDS = [
    ("speech", "Ordinary talk.", '{ at = [0.5, 0.35], tail = [0.5, 0.9], say = "Is it *always* this quiet?" }'),
    ("shout", "Shouting or alarm.", '{ kind = "shout", at = [0.5, 0.4], tail = [0.5, 0.95], say = "Get down!" }'),
    ("thought", "Thinking, not said aloud.", '{ kind = "thought", at = [0.5, 0.35], tail = [0.5, 0.95], say = "They all stopped." }'),
    ("caption", "The narrator, time or place.", '{ kind = "caption", at = [0.08, 0.3], say = "Nobody came back that winter." }'),
    ("ripple", "A watery or magical voice.", '{ kind = "ripple", at = [0.5, 0.35], tail = [0.5, 0.9], say = "I am the *tide*." }'),
    ("ripple-caption", "A magical narrator.", '{ kind = "ripple-caption", at = [0.08, 0.3], say = "Every night, I breathe in." }'),
    ("sfx", "A sound effect.", '{ kind = "sfx", at = [0.5, 0.5], say = "KRASH!" }'),
    ("title", "The title on a cover.", '{ kind = "title", at = [0.5, 0.5], say = "Nightfall", scale = 0.8 }'),
]


def about(path):
    """A preset's first comment line says what it is for."""
    return path.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()


def load():
    cfg = read_toml(CORE / "config.toml")
    samples = read_toml(CORE / "samples/samples.toml")
    house = {"name": "house", "about": "Krea 2: the house style. Inked, earthy, heavy shadows. Used when no look is chosen.", "cfg": cfg}
    looks, letters = [house], [{"name": "house", "about": "The house lettering. Used when no set is chosen.", "cfg": cfg}]
    for p in sorted(PRESETS.glob("*.toml")):
        item = {"name": p.stem, "about": about(p), "cfg": merge(cfg, read_toml(p))}
        if not p.stem.startswith(("look-", "letters-")):
            raise ComixError(f"{p.name}: preset names start with look- or letters-")
        (looks if p.stem.startswith("look-") else letters).append(item)
    for x in looks:
        s = samples.get(x["name"], {})
        x["credit"], x["tested"] = s.get("credit", "No sample yet"), s.get("tested", False)
        x["image"] = f"samples/{x['name']}.jpg" if (CORE / f"samples/{x['name']}.jpg").exists() else ""
    for x in letters:
        L = x["cfg"]["lettering"]
        x["fonts"] = {r: L.get(r, L["font"]) for r in ROLES}
    looks.sort(key=lambda x: (not x["tested"], x["name"] != "house"))
    fonts = read_toml(CORE / "fonts/fonts.toml")
    listed, there = {f for g in fonts.values() for f in g}, {p.name for p in (CORE / "fonts").glob("*.ttf")}
    if listed != there:
        raise ComixError(f"core/fonts/fonts.toml and the fonts folder differ: {', '.join(sorted(listed ^ there))}")
    return cfg, looks, letters, fonts, read_toml(CORE / "layouts.toml")


def family(name):
    return name.rsplit(".", 1)[0]


def draw_kinds(cfg):
    for kind, _, code in KINDS:
        im = Image.new("RGB", (420 * lettering.S, 260 * lettering.S), "#c3ced6")
        lettering.draw_texts(im, {"id": kind, "text": [tomllib.loads("t = " + code)["t"]]}, {**cfg["lettering"], "max_cover": .6})
        im.resize((420, 260), Image.LANCZOS).save(CORE / f"samples/text-{kind}.png", optimize=True)


def layout_code(x):
    names = iter("abcdefgh")
    rows = [[next(names) for _ in range(n)] for n in x["rows"]]
    return f"rows = {json.dumps(rows)}\nheights = {json.dumps(x['heights'])}" + (f"\n{x['extra']}" if "extra" in x else "")


def build():
    cfg, looks, letters, fonts, layouts = load()
    draw_kinds(cfg)
    e = lambda s: escape(str(s))
    out = {}
    out["FACES"] = "\n".join(f'@font-face{{font-family:"{family(f)}";src:url("fonts/{f}");font-display:swap}}' for g in fonts.values() for f in g)
    out["LOOKS"] = "\n".join(f'''<label class="look"><input type="radio" name="look" value="{e(x['name'])}">
<img src="{e(x['image'])}" alt="Sample of {e(x['name'])}" width="640" height="800" loading="lazy">
<span class="body"><b>{e(x['name'])}</b><span>{e(x['about'])}</span>
<small>{e(x['credit'])}. {'Proven in a comic.' if x['tested'] else 'Not tested here yet.'}</small></span></label>''' for x in looks)
    out["LETTERS"] = "\n".join(f'''<label class="set"><input type="radio" name="letters" value="{e(x['name'])}"><b>{e(x['name'])}</b><span>{e(x['about'])}</span>
<span class="demo"><i style="font-family:'{family(x['fonts']['title_font'])}'" class="t">Nightfall</i><i class="c" style="font-family:'{family(x['fonts']['caption_font'])}'">It was raining.</i>
<i class="s" style="font-family:'{family(x['fonts']['font'])}'">WHO&rsquo;S THERE?</i><i class="x" style="font-family:'{family(x['fonts']['sfx_font'])}'">KRASH!</i></span></label>''' for x in letters)
    out["FONTS"] = "\n".join(f'<h3>{e(g.capitalize())}</h3><ul class="fonts">' + "".join(
        f'''<li><p class="try" data-default="{e(TRY[g])}" style="font-family:'{family(f)}'">{e(TRY[g])}</p>
<div><code>{e(f)}</code><span>{e(note)}</span></div></li>''' for f, note in fs.items()) + "</ul>" for g, fs in fonts.items())

    def schematic(x):
        rows = "".join(f'<div style="flex:{h}">{"<i></i>" * n}</div>' for n, h in zip(x["rows"], x["heights"]))
        return f'<div class="page{" bleed" if "extra" in x else ""}">{rows}</div>'
    out["LAYOUTS"] = "\n".join(f'''<article>{schematic(x)}<b>{e(n)}</b><span>{e(x['note'])}</span><pre>{e(layout_code(x))}</pre><button data-copy="{e(layout_code(x))}">Copy layout</button></article>''' for n, x in layouts.items())
    out["KINDS"] = "\n".join(f'''<article><img src="samples/text-{k}.png" alt="Example of {k}" width="420" height="260" loading="lazy"><b>{k}</b><span>{e(note)}</span><pre>{e(code)}</pre><button data-copy="{e(code)}">Copy text line</button></article>''' for k, note, code in KINDS)
    out["PICKERS"] = "\n".join(f'<label>{label}<select data-role="{r}"><option value="">From the set</option>' + "".join(
        f'<optgroup label="{e(g.capitalize())}">' + "".join(f'<option>{e(f)}</option>' for f in fs) + "</optgroup>" for g, fs in fonts.items() if g != "italics") + "</select></label>" for r, label in ROLES.items())
    out["DATA"] = json.dumps({"images": {x["name"]: x["image"] for x in looks}, "fonts": {x["name"]: x["fonts"] for x in letters}}).replace("<", "\\u003c")
    html = (CORE / "engine/styles.template.html").read_text(encoding="utf-8")
    for k, v in out.items():
        html = html.replace("%%" + k + "%%", v)
    PAGE.write_text(html, encoding="utf-8", newline="\n")
    print("Looks (one per story):")
    for x in looks:
        print(f"  {x['name']:<16} {x['about']}{'' if x['tested'] else ' [not tested here yet]'}")
    print("Lettering sets (one per story):")
    for x in letters:
        print(f"  {x['name']:<18} {x['about']}")
    print(f"Fonts, layouts and text kinds, with pictures: {PAGE}")
