<div align="center">

# 📚 Komix

### Story comics for Instagram carousels, drawn by a local image model and lettered by code

[![Python](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Forge Neo](https://img.shields.io/badge/images-Forge%20Neo-8A2BE2)](#-requirements)
[![Windows](https://img.shields.io/badge/platform-Windows%2011-0078D6?logo=windows&logoColor=white)](#-requirements)
[![Instagram](https://img.shields.io/badge/posts%20to-Instagram-E4405F?logo=instagram&logoColor=white)](#-step-6--review-approve-post)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

<img src="docs/readme/hero.jpg" alt="Covers and pages from Tidebound and See You in Spring" width="100%">

<sub><b>Tidebound</b> (<a href="https://www.instagram.com/p/Dg613Ssnepf/">read it</a>) and <b>See You in Spring</b> (<a href="https://www.instagram.com/p/Dg7zj_FnREg/">read it</a>): 20 slides each, made start to finish with Komix.</sub>

</div>

---

## ✨ What it does

Komix turns a **story script written in TOML** into a **finished Instagram carousel**:

| | |
|---|---|
| 🎨 **Draws the panels** | Runs [Forge Neo](https://github.com/Haoming02/sd-webui-forge-classic) locally (Krea 2, plus optional Z-Image or FLUX.2 Klein) and makes several candidates per panel |
| 🧍 **Keeps characters consistent** | `{name}` placeholders put the same character description, word for word, into every prompt |
| 🗯️ **Letters every page** | Speech, thought, shout, caption, SFX and title balloons are drawn in code, never by the image model, and sized to fit |
| 🙈 **Keeps faces clear** | `avoid` boxes keep balloons off faces and key props |
| 📐 **Lays out the pages** | Rows, gutters, borders and full-bleed covers at Instagram's 4:5 `portrait` size |
| 🚀 **Posts safely** | Review, approval code and a practice run come before anything goes live, and the same comic can't be posted twice |

---

## 🔁 The flow

```mermaid
flowchart LR
    A["💡 Idea<br/>story.md"] --> B["🧍 Cast and places<br/>characters.toml<br/>locations.toml"]
    B --> C["📝 Script<br/>scripts/ep01.toml"]
    C --> D{"comix check"}
    D -- mistakes --> C
    D -- ok --> E["🧱 comix render<br/>placeholder preview"]
    E --> F["🎨 comix gen<br/>Forge draws candidates"]
    F --> G["🔍 Contact sheets<br/>set pick = seed"]
    G --> H["🙈 avoid boxes<br/>over faces"]
    H --> I["🗯️ comix render<br/>lettered pages"]
    I -- "no room / wrong look" --> C
    I --> J["📦 comix export<br/>slides, caption, alt text"]
    J --> K["✅ review → approve"]
    K --> L["🚀 post --live"]

    style D fill:#fff3cd,stroke:#d4a017
    style K fill:#d1f2d1,stroke:#2e7d32
    style L fill:#fde2e4,stroke:#E4405F
```

### Step 1 · Start a story

```powershell
.\comix new night-shift --title "Night Shift"
```

This creates `stories/night-shift/` from [`stories/_template/`](stories/_template). Fill in the pitch, plot and episode table in `story.md`, then describe the cast in `characters.toml`.

### Step 2 · Write the script

Each `[[page]]` is one slide and each `[[page.panel]]` is one picture. Prompts describe the shot; the lettering is listed separately.

### Step 3 · Check and preview with placeholders

```powershell
.\comix check  night-shift ep01     # catches mistakes before any GPU time is spent
.\comix render night-shift ep01     # grey boxes in place of images, real lettering
```

<p align="center"><img src="docs/readme/step-render-preview.jpg" alt="Placeholder preview of all 20 slides of See You in Spring" width="720"><br>
<sub>The whole carousel as placeholders: check pacing, layouts and balloon placement before drawing anything.</sub></p>

### Step 4 · Generate and pick

```powershell
.\comix gen night-shift ep01                            # starts and stops its own Forge
.\comix gen night-shift ep01 --panel p1b --seeds 7 8 9  # redo one panel
```

`gen` writes `contact-sheet-*.jpg` files to `output/ep01/`. Choose a candidate for each panel and write its seed in the script as `pick = 1001`. The `*` marks the current pick (the lowest seed if none is set).

<p align="center"><img src="docs/readme/step-contact-sheet.jpg" alt="Contact sheet with two candidates per panel" width="720"><br>
<sub>A contact sheet: two candidates per panel, labelled by panel id and seed.</sub></p>

### Step 5 · Letter, check, export

Add `avoid` boxes over faces, then `render` again. Changing dialogue only needs `render`, not `gen`.

```powershell
.\comix render night-shift ep01
.\comix export night-shift ep01     # instagram/01.jpg…, caption.txt, alt-text.txt
```

<p align="center"><img src="docs/readme/step-final-page.jpg" alt="A finished, lettered Tidebound page" width="420"><br>
<sub>The finished page: chosen panels, layout, captions, speech and emphasis.</sub></p>

> [!TIP]
> Look at every panel before calling a page done: faces, hands, props that change between panels, and balloons covering faces.
> If `render` warns **"no room"**, shorten the line. Don't lower `size_min`.

### Step 6 · Review, approve, post

```mermaid
flowchart LR
    R["comix review<br/>shows slides, caption<br/>+ approval code"] --> O{"Owner approves<br/>this exact version?"}
    O -- no --> X["edit → render → export"] --> R
    O -- yes --> AP["comix approve CODE"] --> P["comix post<br/>(practice run)"] --> L["comix post --live"]
    L --> REC["posts/ep01.json<br/>blocks double posting"]
    style O fill:#fff3cd,stroke:#d4a017
    style L fill:#fde2e4,stroke:#E4405F
```

```powershell
.\comix review  night-shift ep01          # checks the export, shows caption and approval code
.\comix approve night-shift ep01 CODE     # only after the owner has approved what they saw
.\comix post    night-shift ep01          # practice: checks everything, sends nothing
.\comix post    night-shift ep01 --live   # posts it
```

Changing any slide, the caption or the alt text changes the code and cancels the approval. During `--live`, the slides are briefly made public through Tailscale Funnel (port 8443, random path) so Instagram can fetch them.

Next episode: `.\comix episode night-shift ep02`.

---

## 🧩 Templates

Every new story starts from [`stories/_template/`](stories/_template). It is a working example (a clockmaker's shop at midnight) and renders like this:

<p align="center"><img src="docs/readme/template-preview.jpg" alt="The two pages the template story renders" width="760"></p>

<details open>
<summary><b>📝 <code>scripts/ep01.toml</code>: pages, panels, prompts and lettering</b></summary>

```toml
[post]
caption = """
{{title}}, {{episode}}.

Swipe to read. What would you do?
"""
hashtags = ["webcomic", "graphicnovel", "comicart"]

[[page]]
alt = "Iris works late in a clock shop. Every clock stops at once and she looks up in alarm."
rows = [["p1a"], ["p1b", "p1c"]]     # one wide panel, then two side by side
heights = [1.1, 1]

[[page.panel]]
id = "p1a"
prompt = "Wide shot of {shop}. On the right, {iris}, sits at a workbench repairing a pocket watch with tweezers. The left side is dark shelves of clocks."
text = [
  { kind = "caption", at = [0.03, 0.05], say = "Nobody brings clocks in after midnight." },
  { at = [0.3, 0.45], tail = [0.66, 0.52], say = "Almost got you..." },
]

[[page.panel]]
id = "p1b"
scene = true                          # no people: uses the scene prompt
prompt = "Extreme close-up of an antique brass pocket watch lying on a dark wooden workbench, its hands at twelve, dramatic lamp light. No people."
text = [{ kind = "sfx", at = [0.5, 0.2], say = "TOK!", angle = 10 }]

[[page.panel]]
id = "p1c"
prompt = "Close-up of {iris}, looking up in alarm, dark shelves of clocks behind."
text = [{ kind = "thought", at = [0.5, 0.12], tail = [0.8, 0.3], say = "They all stopped." }]
# after gen:  pick = 1001   avoid = [[0.3, 0.35, 0.7, 0.8]]
```

| Key | Meaning |
|---|---|
| `rows` / `heights` | Panel ids top to bottom; panels in the same row sit side by side |
| `prompt` | Shot, action and setting. `{name}` inserts a character or location; `{iris:coat}` picks another outfit |
| `scene` | `true` for panels with no people |
| `pick` | Seed of the chosen candidate |
| `avoid` | `[[left, top, right, bottom], …]` (0 to 1): areas text must not cover |
| `margin = 0` | Full-bleed page such as a cover (add `border = false`) |
| `text.at` / `text.tail` | Balloon centre (or a caption's top-left corner), and where the tail points |
| `*word*` | Emphasis, set in the emphasis font |

</details>

<details>
<summary><b>🧍 <code>characters.toml</code>: one description, reused everywhere</b></summary>

```toml
# Write {iris} in a panel prompt and this description is inserted word for word.
[iris]
look = "Iris, a woman in her late twenties with a round face, light brown skin, short curly auburn hair and round gold glasses"
outfits.default = "a dark green cardigan over a white shirt"
outfits.coat = "a long red wool coat with a black scarf"
# loras = { my_character_lora = 0.8 }   # optional
```

Simple, distinctive designs stay consistent from panel to panel; tiny details don't. One main character per panel works best.

</details>

<details>
<summary><b>📖 <code>story.md</code>: pitch, plot, episodes, continuity</b></summary>

```markdown
## Pitch
One or two sentences: who, what they want, what stands in the way.

## Tone and look
Mood, colours, setting, era. What should a reader feel on the last slide?

## Episodes
| Episode | What happens | Hook (slide 1) | Cliffhanger (last slide) | Status |
|---|---|---|---|---|
| ep01 | | | | draft |

## Continuity notes
Injuries, props, outfits and time of day that must carry over between panels and episodes.
```

</details>

<details>
<summary><b>⚙️ <code>settings.toml</code>: this story's overrides</b></summary>

```toml
presets = ["look-oil", "letters-classic"]   # keep this line above every [section]

[sampling]
seed = 1000
candidates = 2

[page]
format = "portrait"   # portrait 4:5, tall 3:4, square, story 9:16
```

</details>

### 📐 Page layouts

From [`core/layouts.toml`](core/layouts.toml). Numbers are panels per row, top to bottom.

| Layout | Rows | Use it for |
|---|:---:|---|
| `cover` | 1 | One picture to the edges, with the title on it. Slide 1 |
| `splash` | 1 | One framed picture: a reveal or an entrance |
| `two-beats` | 1 · 1 | Big moment, then the reply |
| `slow-reveal` | 1 · 1 | A thin strip of tension, then the payoff |
| `three-strips` | 1 · 1 · 1 | Three wide shots: travel, time passing, calm |
| `wide-then-pair` | 1 · 2 | Set the scene, then two close-ups |
| `story-beat` | 1 · 2 · 1 | The everyday page: scene, exchange, reaction |
| `fast-start` | 2 · 1 · 1 | Two quick shots, then it opens up |
| `four-grid` | 2 · 2 | Four equal shots: fast action or comic timing |

---

## 🎨 Looks

A story picks **one look and one lettering set** with `presets = [...]`, or uses neither and gets the house style. Browse them all in `core/styles.html` (rebuild it with `.\comix styles --open`).

<table>
<tr>
<td align="center"><img src="core/samples/house.jpg" width="140"><br><b>house</b><br><sub>earthy ink (default)</sub></td>
<td align="center"><img src="core/samples/look-pop.jpg" width="140"><br><b>look-pop</b><br><sub>loud pop comic</sub></td>
<td align="center"><img src="core/samples/look-storybook.jpg" width="140"><br><b>look-storybook</b><br><sub>inked animal tales</sub></td>
<td align="center"><img src="core/samples/look-oil.jpg" width="140"><br><b>look-oil</b><br><sub>classical oil</sub></td>
<td align="center"><img src="core/samples/look-retro.jpg" width="140"><br><b>look-retro</b><br><sub>mid-century paperback</sub></td>
</tr>
<tr>
<td align="center"><img src="core/samples/look-ember.jpg" width="140"><br><b>look-ember</b><br><sub>low sunlight</sub></td>
<td align="center"><img src="core/samples/look-noir.jpg" width="140"><br><b>look-noir</b><br><sub>pulp crime</sub></td>
<td align="center"><img src="core/samples/look-fantasy.jpg" width="140"><br><b>look-fantasy</b><br><sub>teal and orange</sub></td>
<td align="center"><img src="core/samples/look-daylight.jpg" width="140"><br><b>look-daylight</b><br><sub>bright painted day</sub></td>
<td align="center"><img src="core/samples/look-gloom.jpg" width="140"><br><b>look-gloom</b><br><sub>misty storybook</sub></td>
</tr>
<tr>
<td align="center"><img src="core/samples/look-film.jpg" width="140"><br><b>look-film</b><br><sub>dark fantasy still</sub></td>
<td align="center"><img src="core/samples/look-zimage.jpg" width="140"><br><b>look-zimage</b><br><sub>Z-Image Turbo</sub></td>
<td align="center"><img src="core/samples/look-klein.jpg" width="140"><br><b>look-klein</b><br><sub>FLUX.2 Klein, fastest</sub></td>
<td></td><td></td>
</tr>
</table>

<sub>`house`, `look-pop` and `look-storybook` are tested in real stories; the others show the style maker's samples until they are tested here.</sub>

## 🗯️ Lettering

<table>
<tr>
<td align="center"><img src="core/samples/text-speech.png" width="150"><br><code>speech</code></td>
<td align="center"><img src="core/samples/text-thought.png" width="150"><br><code>thought</code></td>
<td align="center"><img src="core/samples/text-shout.png" width="150"><br><code>shout</code></td>
<td align="center"><img src="core/samples/text-caption.png" width="150"><br><code>caption</code></td>
</tr>
<tr>
<td align="center"><img src="core/samples/text-sfx.png" width="150"><br><code>sfx</code></td>
<td align="center"><img src="core/samples/text-title.png" width="150"><br><code>title</code></td>
<td align="center"><img src="core/samples/text-ripple.png" width="150"><br><code>ripple</code></td>
<td align="center"><img src="core/samples/text-ripple-caption.png" width="150"><br><code>ripple-caption</code></td>
</tr>
</table>

| Lettering set | For |
|---|---|
| `letters-clean` | Modern graphic novel: clear hand lettering, plain captions |
| `letters-classic` | Literary and period stories: serif titles, old-print captions |
| `letters-adventure` | Westerns, pirates and quests: lively slanted speech |
| `letters-noir` | Crime and mystery: typewriter captions |
| `letters-horror` | Rough brush speech, dripping effects |
| `letters-scifi` | Terminal captions, stencil titles |

Text sizes itself between `size_min` (34) and `size_max` (50): short lines come out large, long ones small. `font = "Kalam-Bold.ttf"` on one piece of text gives a character, letter or sign its own voice. All fonts are under the Open Font or Apache licence, and each licence file sits next to its font in [`core/fonts/`](core/fonts).

---

## 🗂️ Project layout

```
core/                  shared by every story
├─ config.toml         Forge, model, sampling, house style, page formats, lettering
├─ presets/            ready-made looks (look-*) and lettering sets (letters-*)
├─ layouts.toml        page layouts
├─ fonts/              lettering fonts + licences, listed in fonts.toml
├─ samples/            pictures shown in styles.html
├─ styles.html         style browser (generated by `comix styles`, don't edit)
└─ engine/             the code behind the comix command
stories/
├─ _template/          copied by `comix new`
└─ <story>/
   ├─ story.md         pitch, plot, episode list, continuity
   ├─ characters.toml  descriptions reused word for word in prompts
   ├─ locations.toml   recurring places
   ├─ settings.toml    this story's overrides
   ├─ refs/            reference images
   ├─ scripts/         ep01.toml, ep02.toml…
   ├─ posts/           what was approved and posted
   └─ output/          generated, not in git: panels, pages, instagram
```

**Settings cascade** (later wins):

```mermaid
flowchart LR
    A[core/config.toml] --> B[presets] --> C["story settings.toml"] --> D["[settings.*] in an episode script"]
```

---

## 🛠️ Command reference

| Command | What it does |
|---|---|
| `comix new <story> [--title]` | Create a story from the template |
| `comix episode <story> <ep>` | Add an episode (one post) |
| `comix check <story> <ep> [--prompts]` | Check a script and its model files |
| `comix render <story> <ep>` | Draw lettered pages, with placeholders for missing images |
| `comix gen <story> <ep> [--panel ID…] [--seeds N…] [--force]` | Generate panel images that don't exist yet |
| `comix serve` | Keep Forge running between `gen` runs |
| `comix export <story> <ep>` | Write the final slides, caption and alt text |
| `comix styles [--open]` | List looks and lettering, and rebuild `core/styles.html` |
| `comix review <story> <ep>` | Check an export and show its approval code |
| `comix approve <story> <ep> <code>` | Record approval of exactly this version |
| `comix post <story> <ep> [--live]` | Practice posting; with `--live`, really post |
| `comix instagram connect\|status\|disconnect` | Manage the Instagram connection |

Run commands from the repo folder in PowerShell as `.\comix …`.

---

## 📋 Requirements

- **Windows 11** and Python **3.12+** (managed with [uv](https://github.com/astral-sh/uv); the only dependency is Pillow)
- **Forge Neo** installed locally (path in `core/config.toml`). `gen` runs its own copy on port **7861** with its own settings in `.runtime/`, so your usual Forge on 7860 is left alone
- An **8 GB GPU** works: keep `--reserve-vram` at 1.4 or more and keep `--disable-mmap` (it lowers peak RAM use by about 5 GB)
- For posting: an Instagram professional account connected through a Meta app, and [Tailscale Funnel](https://tailscale.com/kb/1223/funnel)

## 🔐 Instagram connection

`.\comix instagram connect` asks for the access token from the Meta app dashboard, checks it, and saves it **encrypted with Windows DPAPI** in `%LOCALAPPDATA%\Comix`. Only your Windows user can read it, and it is never stored in the repo. `status` shows when it expires; `disconnect` deletes it. None of these post anything.

## ⚖️ Licences

- **Code:** [MIT](LICENSE)
- **Krea 2 and its LoRAs:** Krea community licence; commercial use is allowed while total yearly revenue is under $1M (section 2.3, read 2026-12-14). Check it again before earning money from a comic.
- **`look-zimage`** (Z-Image Turbo) and **`look-klein`** (FLUX.2 Klein 4B): Apache 2.0
- **Fonts:** Open Font License or Apache 2.0; see `core/fonts/`
