"""Load and validate config, stories and episode scripts; work out page geometry."""
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "core"
STORIES = ROOT / "stories"
PRESETS = CORE / "presets"
KINDS = {"speech", "thought", "shout", "caption", "sfx", "title", "ripple", "ripple-caption"}


class ComixError(Exception):
    pass


def read_toml(path):
    try:
        return tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise ComixError(f"Missing file: {path}")
    except tomllib.TOMLDecodeError as e:
        raise ComixError(f"{path}: {e}")


def merge(base, over):
    out = dict(base)
    for k, v in over.items():
        # A story's loras replace the shared ones, so a story can drop the house style.
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) and k != "loras" else v
    return out


def with_presets(*layers):
    """core/config.toml, then the presets the story or episode asks for, then the story's and episode's own settings."""
    names = next((x["presets"] for x in reversed(layers) if "presets" in x), [])
    if isinstance(names, str):
        names = [names]
    cfg = read_toml(CORE / "config.toml")
    for n in names:
        if not (PRESETS / f"{n}.toml").exists():
            raise ComixError(f"No preset '{n}'. Presets: {', '.join(sorted(p.stem for p in PRESETS.glob('*.toml')))}")
        cfg = merge(cfg, read_toml(PRESETS / f"{n}.toml"))
    for x in layers:
        cfg = merge(cfg, x)
    return cfg


class Episode:
    def __init__(self, story, name):
        self.story, self.name = story, name
        self.dir = STORIES / story
        if not self.dir.is_dir():
            raise ComixError(f"No story '{story}' in {STORIES}")
        self.script = read_toml(self.dir / "scripts" / f"{name}.toml")
        self.cfg = with_presets(read_toml(self.dir / "settings.toml"), self.script.get("settings", {}))
        self.cast = read_toml(self.dir / "characters.toml")
        self.places = read_toml(self.dir / "locations.toml")
        self.out = self.dir / "output" / name
        self.pages = self.script.get("page", [])
        self._validate()

    @property
    def size(self):
        return self.cfg["formats"][self.cfg["page"]["format"]]

    def panels(self):
        return [p for page in self.pages for p in page["panel"]]

    def _validate(self):
        errs, seen = [], set()
        if self.cfg["page"]["format"] not in self.cfg["formats"]:
            raise ComixError(f"Unknown page format '{self.cfg['page']['format']}'")
        errs += [f"[lettering] {k}: no font '{v}' in core/fonts" for k, v in self.cfg["lettering"].items()
                 if k.endswith("font") and not (CORE / "fonts" / v).is_file()]
        if not self.pages:
            errs.append("the script has no [[page]]")
        if len(self.pages) > self.cfg["export"]["max_slides"]:
            errs.append(f"{len(self.pages)} pages, Instagram allows {self.cfg['export']['max_slides']}")
        for both in self.cast.keys() & self.places.keys():
            errs.append(f"'{both}' is both a character and a location")
        for n, page in enumerate(self.pages, 1):
            ids = [p.get("id") for p in page.get("panel", [])]
            if not ids or None in ids:
                errs.append(f"page {n}: needs panels, each with an id")
                continue
            page.setdefault("rows", [[i] for i in ids])
            if sorted(i for r in page["rows"] for i in r) != sorted(ids):
                errs.append(f"page {n}: rows must list each of its panel ids once: {ids}")
            if len(page.get("heights", page["rows"])) != len(page["rows"]):
                errs.append(f"page {n}: heights needs one number per row")
            for p in page["panel"]:
                if p["id"] in seen or not re.fullmatch(r"[\w-]+", p["id"]):
                    errs.append(f"panel id '{p['id']}' is repeated or has odd characters")
                seen.add(p["id"])
                try:
                    self.prompt(p)
                except ComixError as e:
                    errs.append(str(e))
                for t in p.get("text", []):
                    if t.get("kind", "speech") not in KINDS:
                        errs.append(f"{p['id']}: unknown text kind '{t['kind']}'")
                    if "font" in t and not (CORE / "fonts" / t["font"]).is_file():
                        errs.append(f"{p['id']}: no font '{t['font']}' in core/fonts")
                    if not t.get("say") or len(t.get("at", [])) != 2:
                        errs.append(f"{p['id']}: each text needs say and at = [x, y]")
                    elif t.get("kind") != "title" and t["say"].rstrip("*\"' \n")[-1:] not in tuple(".?!,-\u2014\u2026"):
                        errs.append(f"{p['id']}: end this with punctuation: {t['say']!r}")
                if any(len(b) != 4 for b in p.get("avoid", [])):
                    errs.append(f"{p['id']}: avoid is a list of boxes [left, top, right, bottom]")
        if errs:
            raise ComixError(f"{self.story}/{self.name}:\n  - " + "\n  - ".join(errs))

    def prompt(self, panel):
        """Full prompt: {name} becomes the saved description, {name:outfit} picks an outfit."""
        loras = dict(self.cfg["style"]["loras"])

        def expand(m):
            name, outfit = m[1], m[2]
            if name in self.places and not outfit:
                return self.places[name]["look"]
            if name not in self.cast:
                raise ComixError(f"{panel['id']}: '{m[0]}' is not in characters.toml or locations.toml")
            c = self.cast[name]
            outfits = c.get("outfits", {})
            if outfit and outfit not in outfits:
                raise ComixError(f"{panel['id']}: {name} has no outfit '{outfit}'")
            loras.update(c.get("loras", {}))
            wear = outfits.get(outfit or "default")
            return c["look"] + (f", wearing {wear}" if wear else "")

        if not panel.get("prompt", "").strip():
            raise ComixError(f"{panel['id']}: needs a prompt")
        text = re.sub(r"\{(\w+)(?::(\w+))?\}", expand, panel["prompt"])
        tags = " ".join(f"<lora:{n}:{w}>" for n, w in loras.items())
        return f"{' '.join(text.split())} {self.cfg['style']['scene_prompt' if panel.get('scene') else 'prompt']} {tags}".strip()

    def boxes(self, page):
        """Panel id -> (x, y, w, h) in page pixels."""
        W, H = self.size
        pc = self.cfg["page"]
        m, g = page.get("margin", pc["margin"]), pc["gutter"]
        by_id = {p["id"]: p for p in page["panel"]}
        heights = page.get("heights", [1] * len(page["rows"]))
        out, y = {}, m
        free_h = H - 2 * m - g * (len(heights) - 1)
        for r, (row, hw) in enumerate(zip(page["rows"], heights)):
            h = H - m - y if r == len(heights) - 1 else round(free_h * hw / sum(heights))
            widths = [by_id[i].get("width", 1) for i in row]
            free_w, x = W - 2 * m - g * (len(row) - 1), m
            for c, (i, ww) in enumerate(zip(row, widths)):
                w = W - m - x if c == len(row) - 1 else round(free_w * ww / sum(widths))
                out[i] = (x, y, w, h)
                x += w + g
            y += h + g
        return out

    def gen_size(self, box):
        """Generation size with the panel's shape, in multiples of 64."""
        ratio = box[2] / box[3]
        area = self.cfg["sampling"]["megapixels"] * 1e6
        w = max(384, round((area * ratio) ** 0.5 / 64) * 64)
        h = max(384, round((area / ratio) ** 0.5 / 64) * 64)
        return w, h

    def candidates(self, pid):
        return sorted((self.out / "panels").glob(f"{pid}_s*.png"), key=lambda f: int(f.stem.rsplit("_s", 1)[1]))

    def chosen(self, panel):
        """The picked image, else the first candidate, else None."""
        if "pick" in panel:
            f = self.out / "panels" / f"{panel['id']}_s{panel['pick']}.png"
            return f if f.exists() else None
        return next(iter(self.candidates(panel["id"])), None)
