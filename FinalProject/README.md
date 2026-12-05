# Final project — an LLM on the UNO Q — 11/25

A small language model running on the Arduino UNO Q takes commands over MQTT,
turns them into **skills** (LED matrix, MQTT replies, and — in later stages —
IMU, Pwnagotchi wireless intel, a LoRa channel, and an iPhone voice front-end),
runs them, and reports back. The through-line is **LLM-orchestrated red/blue
threat intelligence**: you speak plain English to the LLM on the Q and it
commands a small fleet. Full plan (layers, priorities, rules of engagement,
dependency flags) lives in the vault note `me193; Final Project.md`.

Command channel (the assignment): `ME193/q/sam/cmd`. The brief uses
`ws://test.mosquitto.org:8080`; this app subscribes over **TCP 1883** — the same
broker and topic space, so a command published over ws:8080 still arrives.

## Build stages

Built in stages so a gradeable artifact exists early (Kat's advice). The code
is structured so later stages only *add* skills and swap one function:

0. **No model** — fixed skill-calls over MQTT prove the `MQTT → dispatcher →
   Bridge → LED matrix` path. ← **this commit**
1. **The gate** — get a small LLM running on the Q; measure it; pick a model
   (`llm_bench.py`). ← **this commit (harness; needs the board for real numbers)**
2. Grammar-constrain the model to the skill-call schema (`grammar/skill_call.gbnf`).
3. Skill library (led_text, imu_yaw, status, refuse).
4. Trust gate + `/status`.  ← core fully gradeable
5. Layer A — MQTT recon + takeover + defense.
6. Layer C — Pwnagotchi wireless intel.
7. Layers D (BadUSB) + B (LoRa) + E (iPhone voice).

## Layout

- `unoq/final-q/` — the App Lab app (deploy with `tools/deploy.py`):
  - `python/main.py` — MQTT in → `interpret()` → skill dispatch → MQTT reply.
    `interpret()` is the one function the LLM slots into at stage 1+; everything
    else stays put.
  - `python/matrix_text.py` — 5×7 font + 8×13 scroll frames (from ArduinoDisplay).
  - `sketch/sketch.ino` — STM32 side: `Bridge.provide("draw", …)` → LED matrix.
- `commander.py` — laptop test client (publish commands, print replies).
- `llm_bench.py` — stage-1 feasibility + ≥2-model comparison harness.
- `grammar/skill_call.gbnf` — the skill-call JSON grammar.

## Skill-call schema

A command is one skill-call, a list of them (run in order), or (stage 1+) plain
English. A skill-call:

```json
{"skill": "led_text", "args": {"text": "HI"}}
```

Skills so far: `led_text` (scroll text), `mqtt_say` (publish `message` to `topic`),
`status` (report current action), `refuse` (decline out-of-scope).

## Run it

```bash
# 1. Deploy to the board (USB or Wi-Fi, per tools/README.md)
python3 tools/deploy.py FinalProject/unoq/final-q

# 2. From the laptop, drive it (stage 0 — no model needed):
cd FinalProject
python commander.py led_text "HI"          # scrolls HI
python commander.py demo                     # HI, then "I am done" over MQTT
python commander.py status

# 3. Stage-1 gate (run ON the board for real numbers):
#    pip install llama-cpp-python, set MODELS paths in llm_bench.py, then:
python3 llm_bench.py
```

`/status` is published (retained) to `ME193/q/sam/status` every 30 s and on every
command, so a monitor can always see the board is alive and what it's doing.

## Hardware notes

- Needs the **4 GB** UNO Q if possible (2 GB works but is tight with LLM +
  MQTT); check the board with `free -h` / `lsblk`.
- `arduino.app_utils` only exists on the board — local import warnings are
  expected; `main.py` guards the import so it still runs off-board for testing.
