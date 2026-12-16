"""Draw pages: panels, borders, captions, bubbles and sound effects."""
import math
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, ImageOps

from project import CORE, ComixError

S = 3  # draw at 3x, then shrink, for smooth edges


@lru_cache
def font(name, size):
    return ImageFont.truetype(str(CORE / "fonts" / name), round(size * S))


def text_fonts(t, L):
    """Lettering settings with the fonts for this text: its own `font`, else the caption font, else the shared one."""
    name = t.get("font") or (L.get("caption_font") if "caption" in t.get("kind", "speech") else None)
    if not name:
        return L
    italic = name.replace("-Bold.", "-BoldItalic.")
    return {**L, "font": name, "emphasis_font": italic if (CORE / "fonts" / italic).exists() else name}


def superellipse(cx, cy, rx, ry, n=2.5, steps=240):
    pts = []
    for i in range(steps):
        c, s = math.cos(i * math.tau / steps), math.sin(i * math.tau / steps)
        pts.append((cx + rx * math.copysign(abs(c) ** (2 / n), c), cy + ry * math.copysign(abs(s) ** (2 / n), s)))
    return pts


def burst(cx, cy, rx, ry, spike, spikes=16):
    """Jagged bubble: an ellipse with spikes of a fixed length, so wide text does not stretch them."""
    pts = []
    for i in range(spikes * 2):
        a = (i + .5) * math.pi / spikes
        k = 0 if i % 2 else spike * (.75 + .25 * (i // 2 % 2))
        pts.append((cx + (rx + k) * math.cos(a), cy + (ry + k) * math.sin(a)))
    return pts


def outlined(d, shapes, lw, fill="white", line="black"):
    """Fill shapes as one merged outline."""
    for p in shapes:
        d.line(p + p[:2], fill=line, width=lw * 2, joint="curve")
    for p in shapes:
        d.polygon(p, fill=fill)


def wavy(pts, amp, waves):
    """Push a closed outline in and out along its normal, for balloons that ripple like water."""
    n, out = len(pts), []
    lengths = [math.dist(pts[i], pts[(i + 1) % n]) for i in range(n)]
    total, run = sum(lengths), 0
    for i, (x, y) in enumerate(pts):
        (ax, ay), (bx, by) = pts[i - 1], pts[(i + 1) % n]
        k = math.dist((ax, ay), (bx, by)) or 1
        o = amp * math.sin(run / total * waves * math.tau)
        out.append((x + (by - ay) / k * o, y - (bx - ax) / k * o))
        run += lengths[i]
    return out


def rect_points(x, y, w, h, step):
    def side(a, b):
        n = max(1, round(math.dist(a, b) / step))
        return [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    c = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    return [p for i in range(4) for p in side(c[i], c[(i + 1) % 4])]


class Rich:
    """Wrapped text where *starred* words use the emphasis font. Sizes are in page pixels."""

    def __init__(self, lines, L, size):
        self.fonts = font(L["font"], size), font(L["emphasis_font"], size)
        self.same = L["font"] == L["emphasis_font"]  # no italic: emphasis is drawn heavier instead
        self.weight = size * L["weight"]  # thickens strokes, so full stops and commas survive on a phone
        self.lines, strong = [], False
        for line in lines:
            runs = []
            for i, part in enumerate(line.split("*")):
                strong ^= i > 0
                if part:
                    runs.append((part, self.fonts[strong], 1.7 if strong and self.same else 1))
            self.lines.append(runs)
        self.step = size * 1.1
        self.widths = [sum(f.getlength(p) for p, f, _ in runs) / S for runs in self.lines]
        self.w = max(self.widths)
        self.cap = size * .7
        self.h = self.step * (len(self.lines) - 1) + self.cap

    def draw(self, d, x, y, centre):
        """x, y = top-left of the text block."""
        for i, (runs, lw) in enumerate(zip(self.lines, self.widths)):
            cx = (x + (self.w - lw) / 2 if centre else x) * S
            for part, f, heavy in runs:
                d.text((cx, (y + self.cap + self.step * i) * S), part, font=f, fill="black", anchor="ls",
                       stroke_width=self.weight * heavy * S, stroke_fill="black")
                cx += f.getlength(part)


def wraps(say, L, size):
    """The most even way to break the text into 1, 2, 3... lines."""
    f, words = font(L["font"], size), say.split()
    width = lambda line: f.getlength(line.replace("*", ""))
    target, best = max(map(width, words)), {}
    full = width(" ".join(words))
    while True:
        lines = [words[0]]
        for w in words[1:]:
            if width(f"{lines[-1]} {w}") <= target:
                lines[-1] += " " + w
            else:
                lines.append(w)
        best.setdefault(len(lines), lines)
        if len(lines) == 1:
            return list(best.values())
        target = min(full, target * 1.04) if target * 1.04 < full else full


def natural_size(t, L):
    """Few words are large and many words small, between size_min and size_max."""
    if "size" in t:
        return t["size"]
    lo, hi = L["size_min"], L["caption_max" if "caption" in t.get("kind", "speech") else "size_max"]
    n = len(t["say"].replace("*", ""))
    return hi - (hi - lo) * min(1, max(0, (n - L["short"]) / (L["long"] - L["short"])))


class Bubble:
    """One caption or balloon, measured for one size and one way of wrapping."""

    def __init__(self, t, L, size, lines):
        self.t, self.kind = t, t.get("kind", "speech")
        self.caption = "caption" in self.kind
        r = self.rich = Rich(lines, L, size)
        if self.caption:
            q = size * .42
            self.rx, self.ry, self.spike = r.w / 2 + q, r.h / 2 + q, 0
            self.shape = abs(math.log(r.w / r.h / 7))
            return
        # The smallest oval that holds every line's corners, then a margin.
        a, b, n, k = r.w / 2, r.h / 2 + size * .45, 2.5, 0
        for i, w in enumerate(r.widths):
            top = -r.h / 2 + r.step * i
            for y in (top, top + r.cap):
                k = max(k, ((w / 2 / a) ** n + abs(y / b) ** n) ** (1 / n))
        self.spike = size * .5 if self.kind == "shout" else 0
        self.rx, self.ry = a * k + size * .42, b * k + size * .22
        self.shape = abs(math.log(self.rx / self.ry / 1.9))

    @property
    def half(self):
        return self.rx + self.spike, self.ry + self.spike


def hits(a, b, gap=0):
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def place(t, L, size, w, h, taken, faces):
    """Best wrap and position near `at` that stays inside the panel and off faces and other text."""
    best, L = None, text_fonts(t, L)
    kind = t.get("kind", "speech")
    say = " ".join(t["say"].split()).replace("'", "\u2019")
    if L["uppercase"] and "caption" not in kind:
        say = say.upper()
    reach = L["reach"] * min(w, h)
    for lines in wraps(say, L, size):
        b = Bubble(t, L, size, lines)
        ex, ey = b.half
        if 2 * ex > w - 12 or 2 * ey > h - 12 or (2 * ex) * (2 * ey) > L["max_cover"] * w * h:
            continue
        if ex / ey < (1.8 if b.caption else 1.15) * L.get("slim", 1) and len(lines) > 2:
            continue  # a tall thin column of words reads badly
        x0, y0 = t["at"][0] * w, t["at"][1] * h
        if b.caption:  # at = top-left corner
            x0, y0 = x0 + ex, y0 + ey
        x0, y0 = min(max(x0, ex + 6), w - ex - 6), min(max(y0, ey + 6), h - ey - 6)
        for ring in range(9):
            for i in range(ring * 8 or 1):
                an = i * math.tau / (ring * 8 or 1)
                x, y = x0 + reach * ring / 8 * math.cos(an), y0 + reach * ring / 8 * math.sin(an)
                if not (ex + 5 <= x <= w - ex - 5 and ey + 5 <= y <= h - ey - 5):
                    continue
                cost = b.shape + 2.5 * ring / 8
                if best and cost >= best[0]:
                    continue
                box = (x - ex, y - ey, x + ex, y + ey)
                # An oval leaves its corners free, so it may come a little closer to a face.
                c = 0 if b.caption else .1
                core = (x - ex * (1 - c), y - ey * (1 - c), x + ex * (1 - c), y + ey * (1 - c))
                if any(hits(box, o, 6) for o in taken) or any(hits(core, o) for o in faces):
                    continue
                if (tail := t.get("tail")) and not b.caption:
                    if math.hypot((tail[0] * w - x) / ex, (tail[1] * h - y) / ey) < 1.12:
                        continue  # no room left for the tail
                best = cost, b, x, y, box
    return best


def fit(texts, L, w, h, taken, faces):
    """Use the largest sizes at which all of a panel's text fits together."""
    want = [natural_size(t, L) for t in texts]
    cap, tight = max(want, default=0), True
    while True:
        boxes, out = list(taken), []
        for t, size in zip(texts, want):
            found = place(t, L, size if "size" in t else max(L["size_min"], min(size, cap)), w, h, boxes, faces)
            if not found:
                break
            out.append(found[1:4])
            boxes.append(found[4])
        else:
            return out
        if cap > L["size_min"]:
            cap = max(L["size_min"], cap - 1)
        elif not tight:
            return None
        else:  # smallest size already: allow bigger bubbles, further away
            tight, L = False, {**L, "max_cover": L["max_cover"] * 1.5, "reach": L["reach"] * 2, "slim": .6}


def draw_sign(im, t, L):
    """A sound effect or title. Returns the box it covers, in page pixels."""
    w, h = im.size
    kind, say = t["kind"], t["say"].strip()
    scale = t.get("scale", 1)
    f = font(t.get("font", L[kind + "_font"]), L[kind + "_size"] * scale)
    sw = round(7 * S * scale)
    d = ImageDraw.Draw(im)
    l, tp, r, b = d.textbbox((0, 0), say, font=f, stroke_width=sw)
    tile = Image.new("RGBA", (round(r - l) + 8, round(b - tp) + 8))
    ImageDraw.Draw(tile).text((4 - l, 4 - tp), say, font=f, fill=t.get("color", "#f2c230"), stroke_width=sw, stroke_fill="black")
    tile = tile.rotate(t.get("angle", 8 if kind == "sfx" else 0), expand=True, resample=Image.BICUBIC)
    x, y = round(t["at"][0] * w - tile.width / 2), round(t["at"][1] * h - tile.height / 2)
    im.paste(tile, (x, y), tile)
    return x / S, y / S, (x + tile.width) / S, (y + tile.height) / S


def tail_shape(b, x, y, tip, L):
    """A curved tail that points at the speaker and stops before it gets too long."""
    dx, dy = tip[0] - x, tip[1] - y
    dist = math.hypot(dx, dy)
    co, si = dx / dist, dy / dist
    edge = 1 / math.hypot(co / b.rx, si / b.ry)
    length = min(dist, edge + L["tail_max"])
    bend = (length - edge) * .22 * (1 if dx * dy < 0 else -1)
    start, half = edge * .6, min(19, b.ry * .34)
    left, right = [], []
    for i in range(13):
        k = i / 12
        along, off, hw = start + (length - start) * k, bend * 4 * k * (1 - k) * .5, half * (1 - k) ** .8
        left.append((x + co * along - si * (off + hw), y + si * along + co * (off + hw)))
        right.append((x + co * along - si * (off - hw), y + si * along + co * (off - hw)))
    return left + right[::-1]


def draw_bubble(im, b, x, y, L):
    d = ImageDraw.Draw(im)
    h, w = im.size[1] / S, im.size[0] / S
    r, kind, rx, ry = b.rich, b.kind, b.rx, b.ry
    up = lambda pts: [(px * S, py * S) for px, py in pts]
    ripple = ("#e4f7fa", "#12556b")
    if b.caption:
        if kind == "ripple-caption":
            box = rect_points(x - rx, y - ry, 2 * rx, 2 * ry, 2)
            outlined(d, [up(wavy(box, 2.5, round((rx + ry) / 7)))], 3 * S, *ripple)
        else:
            d.rectangle([v * S for v in (x - rx, y - ry, x + rx, y + ry)], fill=L["caption_fill"], outline="black", width=4 * S)
        r.draw(d, x - r.w / 2, y - r.h / 2, False)
        return
    body = burst(x, y, rx, ry, b.spike) if kind == "shout" else superellipse(x, y, rx, ry)
    if kind == "ripple":
        body = wavy(body, 3, round((rx + ry) / 9))
    shapes = [up(body)]
    if tail := b.t.get("tail"):
        tip = tail[0] * w, tail[1] * h
        if kind == "thought":
            a = math.atan2(tip[1] - y, tip[0] - x)
            co, si = math.cos(a), math.sin(a)
            edge = 1 / math.hypot(co / rx, si / ry)
            gap = min(L["tail_max"], max(0, math.hypot(tip[0] - x, tip[1] - y) - edge))
            for k, rad in ((.25, 12), (.6, 9), (.92, 6)):
                shapes.append(up(superellipse(x + co * (edge + gap * k), y + si * (edge + gap * k), rad, rad, 2, 40)))
        else:
            shapes.append(up(tail_shape(b, x, y, tip, L)))
    outlined(d, shapes, 4 * S, *(ripple if kind == "ripple" else ()))
    r.draw(d, x - r.w / 2, y - r.h / 2, True)


def draw_texts(im, panel, L):
    """Draw all of a panel's text. panel["avoid"] lists boxes, usually faces, that bubbles must not cover."""
    w, h = im.size[0] / S, im.size[1] / S
    texts = panel.get("text", [])
    taken = [draw_sign(im, t, L) for t in texts if t.get("kind") in ("sfx", "title")]
    texts = [t for t in texts if t.get("kind") not in ("sfx", "title")]
    faces = [(a * w, b * h, c * w, d * h) for a, b, c, d in panel.get("avoid", [])]
    placed = fit(texts, L, w, h, taken, faces)
    if placed is None:
        print(f"  warning: {panel['id']}: no room for the text at size {L['size_min']}, so it overlaps something. Shorten it, move it, or change `avoid`.")
        placed = []
        for t in texts:
            found = place(t, {**L, "max_cover": 1, "slim": 0}, L["size_min"], w, h, [], []) or place({**t, "tail": None}, {**L, "max_cover": 1, "slim": 0}, L["size_min"], w, h, [], [])
            if not found:
                raise ComixError(f"{panel['id']}: this text is too long for its panel: {t['say']!r}")
            placed.append(found[1:4])
    for b, x, y in placed:
        draw_bubble(im, b, x, y, L)
    return placed


def placeholder(size, pid):
    im = Image.new("RGB", size, "#8d949c")
    ImageDraw.Draw(im).text((size[0] / 2, size[1] / 2), pid, font=font("Bangers-Regular.ttf", 60), fill="#5d646c", anchor="mm")
    return im


def render_page(ep, page):
    W, H = ep.size
    pc = ep.cfg["page"]
    out = Image.new("RGB", (W * S, H * S), pc["background"])
    boxes = ep.boxes(page)
    for p in page["panel"]:
        x, y, w, h = (v * S for v in boxes[p["id"]])
        src = ep.chosen(p)
        if src:
            im = ImageOps.fit(Image.open(src).convert("RGB"), (w, h), Image.LANCZOS, centering=p.get("focus", (.5, .5)))
        else:
            im = placeholder((w, h), p["id"])
        draw_texts(im, p, ep.cfg["lettering"])
        if page.get("border", pc["border"]):
            ImageDraw.Draw(im).rectangle((0, 0, w - 1, h - 1), outline="black", width=pc["border"] * S)
        out.paste(im, (x, y))
    return out.resize((W, H), Image.LANCZOS)


def contact_sheets(ep, per_sheet=12):
    """One row per panel with its candidates and seeds, for choosing `pick`."""
    for old in ep.out.glob("contact-sheet*.jpg"):
        old.unlink()
    rows = [(p, c) for p in ep.panels() if (c := ep.candidates(p["id"]))]
    th, lab, paths = 360, 34, []
    for start in range(0, len(rows), per_sheet):
        strips = []
        for p, files in rows[start:start + per_sheet]:
            ims = [ImageOps.contain(Image.open(f).convert("RGB"), (2000, th)) for f in files]
            strip = Image.new("RGB", (sum(i.width + 12 for i in ims), th + lab), "white")
            d, x = ImageDraw.Draw(strip), 0
            for f, im in zip(files, ims):
                strip.paste(im, (x, lab))
                label = f"{p['id']}  pick = {f.stem.rsplit('_s', 1)[1]}" + ("  *" if f == ep.chosen(p) else "")
                d.text((x + 4, 4), label, font=font("ComicNeue-Bold.ttf", 24 / S), fill="black")
                x += im.width + 12
            strips.append(strip)
        sheet = Image.new("RGB", (max(s.width for s in strips), sum(s.height + 10 for s in strips)), "white")
        y = 0
        for strip in strips:
            sheet.paste(strip, (0, y))
            y += strip.height + 10
        paths.append(ep.out / f"contact-sheet-{len(paths) + 1:02}.jpg")
        sheet.save(paths[-1], quality=90)
    return paths
