# Comix

Story comics for Instagram posts (carousels). Working name. Read `README.md` for the layout and commands.

- Shared settings go in `core/config.toml`; anything specific to one story goes in that story's folder. Never put story content in `core/`.
- Start a story with `.\comix new <slug>`, never by copying another story. Improvements every story should get go in `core/` or `stories/_template/`.
- The template must stay a working example: after changing the engine or template, make a throwaway story, run `check` and `render`, look at the pages, then delete it.
- Always look at the generated panels and rendered pages before calling an episode done. Check faces, hands, props that change between panels, and bubbles covering faces.
- Looks and lettering sets shared by stories are presets in `core/presets/`. Pick them with `presets = [...]` in the story; do not copy their contents into it.
- Choosing a style: use what the owner picked in `core/styles.html`. If they did not pick, run `.\comix styles`, choose the look and lettering that suit the story, and say why when you show the script.
- After changing a preset, font, layout or sample, run `.\comix styles` to rebuild `core/styles.html`; never edit that file. New fonts need a line in `core/fonts/fonts.toml`. After testing a look, replace its picture in `core/samples/` and update `samples.toml`.
- Dialogue is drawn by the engine, never by the image model.
- Panels: one main character each works best. Reuse `{name}` descriptions, do not retype them.
- `comix gen` runs its own Forge on 127.0.0.1:7861 with a copy of Forge's settings (`.runtime/`), so the owner's `config.json` and port 7860 are left alone.
- Keep `--reserve-vram` at 1.4 or more: lower values sometimes spill out of the 8 GB card and run about 30 times slower.
- Lettering sizes itself between `size_min` and `size_max`. After picking images, set `avoid` boxes over every face, then `render`. Fix each "no room" warning by shortening the line, not by lowering `size_min`.
- Keep pages at 4:5 (`portrait`). Instagram's publishing API refuses taller images, and allows 20 slides.
- Never read out, print or ask for the Instagram token. The owner enters it with `comix instagram connect`. Never post a comic the owner has not approved: send them the slides, caption and code from `comix review`, and run `approve` and `post --live` only after they approve that version in chat.
- Keep `--disable-mmap`: it cuts Forge's peak memory use by about 5 GB on this 32 GB machine.
