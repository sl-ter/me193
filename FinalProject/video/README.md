# Final project videos — 12/11

The two writeup videos for the Bjorn × UNO Q final, built with **Manim**
(ManimCE 0.22) — the Python animation engine Grant Sanderson wrote for the
3Blue1Brown videos.

| File | Covers | Length | Voiceover |
|---|---|---|---|
| `system_overview.py` → `system_overview.mp4` | how the whole system works (command → LLM → skills → tools → brief back) | ~52 s | none (per assignment) |
| `transformer.py` → `transformer.mp4` | how the transformer turns a sentence into an action | 2–4 min | Sam's (narration script kept privately in the vault) |

Rendered `.mp4`s and the `media/` tree are gitignored (large binaries); the
source `.py` + scripts are the committed, reproducible masters. Upload the
`.mp4`s to the Notion page.

## Render

```bash
cd ~/Code/Projects/me193/FinalProject/video
python3.13 -m venv .venv && ./.venv/bin/pip install manim   # first time; needs `brew install cairo pango`
./.venv/bin/python -m manim -qh -o system_overview.mp4 system_overview.py SystemOverview   # 1080p60 final
./.venv/bin/python -m manim -ql system_overview.py SystemOverview                           # fast 480p preview
```

LaTeX-free (all text via Pango) so no TeX install is needed. The `.venv` is not
relocatable — if this folder moves, delete and rebuild it.
