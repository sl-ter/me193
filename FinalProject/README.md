# Final project — an LLM on the Arduino UNO Q

A small language model running **on** the Arduino UNO Q takes commands over MQTT, turns
them into **skills**, acts, and reports back — the through-line is **LLM-orchestrated
red/blue threat intelligence**: you speak plain English to the LLM on the Q and it runs a
real security operation, from fleet recon over the class MQTT fabric to driving a physical
offensive gadget (**Bjorn**, a Pi Zero) through recon → break-in → loot, then briefs you
back in English.

Three devices, nothing else: **the Q** (the natural-language brain), **Bjorn** (the
offensive tool the Q drives over the hotspot), and **a laptop** (the console *and* the
consenting victim). The attack runs over a phone hotspot that holds only those devices — so
it stays scoped to gear the operator owns, off any production network. (Code deploys to the
Q over USB, so development doesn't depend on the hotspot.)

> **Rules of engagement:** targets are the operator's own devices only (and classmates' Qs
> *with opt-in* for the MQTT demo). Never the Tufts network or any non-consenting host. The
> RoE is part of the writeup, not an afterthought.

## How it works

```
English command ─MQTT→ Q's LLM ─(two-pass)→ skills / drive Bjorn ─→ act ─MQTT→ brief back
```

- **Runtime:** the LLM runs on the Q's Linux side via Arduino's first-party **`arduino:llm`
  brick** (a `llama-server` sidecar, OpenAI API) — no hand-built runtime. Board model:
  **Qwen3.5-0.8B-Q4_0** (won the on-board comparison: 100% skill-call / 100% refusal).
- **Reasoning agent (not a router):** `interpret()` is a **two-pass loop** — pass 1 routes the
  command to skills; when it gathers observations (e.g. `mqtt_recon`), pass 2 reasons over them
  and writes a plain-English brief. A GBNF grammar is kept only as a parse fallback (it
  suppresses the thinking step, so it's not primary).
- **Layer A (red/blue over MQTT):** `mqtt_recon` passively watches the whole `ME193/q/+/` bus
  (sees every Q, acts only on its own `cmd`); a **signed-command guard** (HMAC + nonce +
  timestamp) drops forged/replayed "takeover" commands.
- **Layer C (Bjorn, the centerpiece):** the Q drives Bjorn's web API (`BJORN_URL`, http on
  `:8000`) over the hotspot to scan / brute-force / exfil the laptop, then turns Bjorn's
  `netkb` + loot into a brief. The laptop runs a defense gradient on one IP — weak SSH `:22`
  falls, key-only SSH `:2201` holds, plus a weak MySQL and SMB — so identical attacks land or
  fail on config alone.

## Web console

A browser console to talk to the on-board LLM and watch it think, over MQTT WebSockets —
served via GitHub Pages:

**https://sl-ter.github.io/me193/FinalProject/console/**

The narrated demo (C2 map + a one-click-per-step walkthrough, with a live LED-eye and Bjorn
panel) is at **https://sl-ter.github.io/me193/FinalProject/demo/**.

(Both need `final-q` running on the board. Source: `console/index.html`, `demo/index.html`.)

## Layout

- `unoq/final-q/` — the App Lab app (deploy with `../../tools/deploy.py`):
  - `python/main.py` — MQTT in → `interpret()` (LLM, two-pass) → skill dispatch → MQTT reply;
    the 11 skills, `mqtt_recon`, and the (default-off) signed-command guard live here.
  - `python/bjorn.py` — stdlib (`urllib`) client for Bjorn's web API over the hotspot: scan
    (`/scan_now`), read `netkb` (`/netkb_data_json`), and a deterministic host/loot summary.
  - `python/matrix_eye.py` — the animated 8×13 LED eye: warming line, idle look-around + blink,
    and a spinning loader while handling a command (doubles as the warm/cold tell).
  - `python/matrix_text.py` — 5×7 font + scroll frames for the LED matrix.
  - `sketch/sketch.ino` — STM32 side: `Bridge.provide("draw", …)` → LED matrix.
- `unoq/llm-bench-board/` — on-board ≥2-model comparison app (a deliverable artifact).
- `unoq/llm-tune/`, `unoq/llm-probe/` — latency/accuracy sweep + proof-of-life apps.
- `commander.py` — laptop test client (publish commands, print replies; `--sign` support).
- `console/index.html` — the web console (above).
- `demo/index.html` — the narrated C2 "command center" map + guided walkthrough (GitHub Pages).
- `demo-range/setup.sh` — builds the four victim containers (SSH weak/hardened, SQL, SMB) on the
  current hotspot IP; all fake loot, no persistent changes (`teardown.sh` reverts).
- `llm_bench.py` — earlier laptop pre-filter harness.
- `grammar/skill_call.gbnf` — the skill-call grammar (fallback path).

## Skill-call schema

A command is plain English, a single skill-call, or a list of them (run in order):

```json
{"skill": "led_text", "args": {"text": "HI"}}
```

The model can call exactly one of **eleven** skills — the whole safety surface: `led_text`
(scroll the matrix), `mqtt_say` (publish to a topic), `mqtt_recon` (map the class bus),
`bjorn_scan` (task Bjorn to sweep the network), `bjorn_attack` (one Bjorn action on one
`host:port`), `explain_targets` (describe the discovered hosts/services), `bjorn_explain`
(explain the gadget), `explain_system` (big-picture overview), `status` (report current
action), `answer` (benign chat / question), `refuse` (decline out-of-scope).

## Run it

```bash
# 1. Deploy the app to the board (USB or Wi-Fi; see ../tools/README.md)
python3 tools/deploy.py FinalProject/unoq/final-q
#    The arduino:llm brick auto-launches the model sidecar. Install models headlessly
#    via the App-CLI daemon (PUT :8800/v1/models/<id>) — see the session log.

# 2. Drive it from the laptop (use the repo venv so paho is available):
cd FinalProject
/path/to/venv/bin/python commander.py nl "write HI then tell me over MQTT you are done"
/path/to/venv/bin/python commander.py nl "scan the fleet and tell me who looks interesting"
/path/to/venv/bin/python commander.py status

# 3. Or just open the web console (above) and talk to it there.
```

`/status` is published (retained) to `ME193/q/sam/status` every 30 s and on every command, so a
monitor — or the console — always sees the board is alive and what it's doing.

## Notes

- `arduino.app_utils` / the `arduino:llm` brick only exist on the board; `main.py` guards those
  imports so it still runs off-board for linting/tests. Don't `pip install` them.
- Model weights (~GB) and bench outputs are git-ignored; the app installs models on the board.
