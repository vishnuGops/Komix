# Comix

Story comics for Instagram. Forge Neo draws the panels; Comix lays out the slides and adds the lettering.
(Working name.)

## Layout

```
core/               shared by every story
  config.toml       Forge, model, sampling, house style, page formats, lettering
  fonts/            lettering fonts (Open Font or Apache licence, files alongside)
  styles.html       browse and choose looks, lettering, fonts and layouts (made by `comix styles`)
  layouts.toml      page layouts shown there
  samples/          pictures shown there
  presets/          ready-made looks (look-*) and lettering sets (letters-*)
  engine/           the code behind the comix command
stories/
  _template/        copied by `comix new`
  <story>/
    story.md        pitch, plot, episode list, continuity
    characters.toml descriptions reused word for word in prompts
    locations.toml  recurring places
    settings.toml   this story's overrides of core/config.toml
    refs/           reference images
    scripts/        ep01.toml, ep02.toml...: pages, panels, prompts, dialogue, caption
    output/         generated, not in git: panels, pages, instagram
```

Settings apply in this order, later wins: `core/config.toml`, presets, the story's `settings.toml`, `[settings.*]` in an episode script.

## Looks and lettering

Open `core/styles.html` to browse every look, lettering set, font, page layout and balloon, and copy a choice for Claude.
`.\comix styles` lists them in the terminal and rebuilds the page; add `--open` to open it.

Put this at the top of a story's `settings.toml`, above any `[section]`:

```
presets = ["look-oil", "letters-classic"]
```

Use one look and one lettering set, or neither for the house style. Each file in `core/presets/` says what it is for.
Anything the story sets itself still wins, so a story can take a preset and change one font.
`font = "Kalam-Bold.ttf"` on a single piece of text gives a character, letter or sign its own voice.

## Make a comic

Run from this folder in PowerShell.

```
.\comix new night-shift --title "Night Shift"
.\comix check  night-shift ep01      # find mistakes before generating
.\comix render night-shift ep01      # preview layout and lettering with placeholders
.\comix gen    night-shift ep01      # make the images; starts and stops Forge itself
.\comix render night-shift ep01
.\comix export night-shift ep01      # slides, caption.txt and alt-text.txt
.\comix episode night-shift ep02     # next post
```

After `gen`, open the `contact-sheet-*.jpg` files in `output/ep01/` and put the seed you like in the script as `pick = 1001`.
Without a `pick` the lowest seed is used.

- Redo one panel: `.\comix gen night-shift ep01 --panel p1b --seeds 7 8 9`
- `gen` never replaces an existing image unless you add `--force`, and tells you which are out of date.
- Changing dialogue needs only `render`, not `gen`.
- Doing several runs: leave `.\comix serve` open in another window to skip Forge's start-up.

## Instagram connection

`.\comix instagram connect` asks for the access token from the Meta app dashboard and saves it encrypted in
`%LOCALAPPDATA%\Comix`, readable only by this Windows user. `status` checks it and says when it expires. `disconnect` deletes it. None of these post anything.

## Post a comic

```
.\comix review  night-shift ep01          # checks the export, shows the caption and an approval code
.\comix approve night-shift ep01 CODE     # only after the owner has approved what they saw
.\comix post    night-shift ep01          # practice: checks everything, sends nothing
.\comix post    night-shift ep01 --live   # posts it
```

Any change to a slide, the caption or the alt text changes the code and cancels the approval. What was approved and
posted is kept in `stories/<story>/posts/`, which also stops a comic from being posted twice.
During `--live` the slides are public through Tailscale Funnel (port 8443, random path) for a few minutes.

## Licences

- Krea 2 and its LoRAs: the Krea community licence allows commercial use while total yearly revenue is under $1 million
  (section 2.3, read 2026-12-14). Check it again before earning money from a comic.
- `look-zimage` (Z-Image Turbo) and `look-klein` (FLUX.2 Klein 4B): Apache 2.0.
