# Campus navigator — 11/23

A walking guide to Nolop that uses **no GPS and no Wi-Fi positioning**. It is built on the [activity wearable](../ActivityWearable/README.md): the same UNO Q and MPU-6050 on the right shin, and the same step-counting neural net. A small policy network, **behavior-cloned** from a handful of walks, tells the wearer what to do next: straight, left, right, stairs, U-turn, or arrived. The assignment: build on the step counter; use at most 10 full walks, DAgger corrections included; train on both partners' data; and provide a UI for training, navigating and DAgger correction.

Status (2026-11-23): **done and graded.** Trained on 6 walks by Sam and Courtland (4 demonstrations + 2 DAgger corrections); it then guided Sam, and a volunteer who didn't know the way, from the classroom to Nolop with no corrections. Results are under [What we walked](#what-we-walked-1123); the Notion figures are in `figures/notion/` (`notion_figures.py`).

## How it works

**One route, from a fixed start.** An IMU only measures changes (steps taken, degrees turned), never where you are. So every walk starts at the same spot, facing the same way, and everything is measured from there. Ten demonstrations can only teach the states they visit, which is one route. Guiding someone from anywhere in the building would need landmarks, which is what the camera would be for.

**At every step** the board computes six numbers (`nav.py`, shared by the board and training):

| Feature | From |
|---|---|
| steps since the start | the wearable's step net (`steps.py`), shin only. The phone is the screen now, not a sensor; the net was trained with the phone missing 30% of the time. |
| heading since the start (+ = left) | the gyro's rotation about gravity, integrated. The 2 s stand-still at the start gives the gyro's zero and the direction of gravity. Gravity is then carried along by the gyro and pulled back toward the accelerometer whenever the shin isn't accelerating. There's no magnetometer, so there's no compass. |
| x, y (strides) | dead reckoning: each step moves one stride along the heading |
| steps since the last turn, turns so far | a turn = the heading settles more than 50° from the last settled heading |

**The policy** is a 6 → 32 → 32 → 6 MLP, trained in PyTorch (`train_nav.py`) and run on the board in numpy. A new instruction must win 2 steps in a row before it shows. The phone speaks it aloud, and the LED matrix shows an arrow.

**Labels without labeling during the walk.** The demonstrator just walks; the only live taps are Stairs at the top and at the bottom. Afterwards, `label_walks.py` works out the instructions from what the walker did:
- each turn in the heading becomes LEFT/RIGHT from 7 steps before it starts. That's about 3 m of warning after the step net's ~1.3 s delay and the 2-step hold.
- the first step counts from the start's facing, so a turn made before it still counts
- the two Stairs taps become STAIRS, but a turn leading onto the stairs keeps its label ("left", then "stairs")
- a turn's warning starts at least 4 steps after the last turn ends, so "straight" shows between close turns
- a turn of more than 135° becomes U-TURN (two same-way turns at most 4 steps apart count as one: a hesitant U-turn)
- the last steps become ARRIVED

These go into a short, editable `<walk>_labels.json` per walk. This is the data correction before training: move or delete an event, or add `"exclude": true` to keep a bad walk out of training.

**Augmentation**, so a few walks are enough: every walk is replayed 40 times with 0.8–1.25× the steps (stride), ±8% turn size, gyro drift up to ±0.15°/step and 3° of noise, and the route features are recomputed from that.

**DAgger.** In Correct mode the policy guides, and the person who knows the way taps the right instruction whenever it's wrong. The correction covers that step and the next 4. Steps nobody corrected keep what the policy showed. Those walks join the training set, and the policy is retrained.

**Evaluation:** leave one walk out, with the board's 2-step hold. Reported per instruction: shown or missed, how many steps after its labeled start it appeared, and false alarms on straight stretches.

## The walks (≤ 10 in all)

Plan: 4 demonstrations (Sam ×2, partner ×2), then 2 DAgger walks. That's 6, leaving 4 spare. The graded runs use Navigate mode with no corrections.

**Every walk, the same way:**
1. Wear the rig on the right shin as always (USB-C up). The phone is in your hand, on the page.
2. Stand **on the marked start spot, facing the start direction**.
3. Choose the mode, type who's wearing it, press **Start**, and **stand still** until the matrix stops counting down.
4. Walk. **Demonstrate**: walk the route at a normal pace, the same path every time, and tap **Stairs** at the top step and again at the bottom. **Correct**: the wearer follows the spoken instructions, and whoever knows the way holds the phone and taps the right instruction when it's wrong.
5. At Nolop's door, press **Stop**.

## What we walked (11/23)

Route: right at the start, a ~30-step hallway, left into the stairwell, 23 stair steps curving left, a U-turn to the left at the bottom, ~10 steps, left, Nolop.

| Walk | Who | Steps | Used for |
|---|---|---|---|
| `CD_demo_131027` | Courtland | 107 | **excluded**: Stairs never tapped, and its hallway (40 steps) and ending don't match the rest |
| `CD_demo_131242`, `CD_demo_131424` | Courtland | 92, 92 | training |
| `SL_demo_131656`, `SL_demo_131842` | Sam | 87, 93 | training |
| `CD_dagger_133205` | Courtland wearing, Sam correcting | 101 | training (8 corrections) |
| `SL_dagger_133442` | Sam wearing, Courtland correcting | 115 | training (6 corrections; the gaps between them filled by hand) |
| `SL_nav_140530` | Sam | 103 | **graded run 1**: every instruction in order, no corrections |
| `VOL_nav_141056` | a volunteer who didn't know the way | 98 | **graded run 2**: every instruction in order, no corrections |
| `CD_nav_135754`, `_140021`, `_140204` | Courtland | 122, 76, 70 | test runs. `_140021` said "arrived" at the bottom of the stairs: his whole route came out ~50° clockwise of the training walks (start facing off, or a bigger first turn), and the policy reads heading since the start |
| `SL_nav_140459`, `VOL_nav_141000` | | 7, 30 | false starts |

**Held out** (each training walk replayed through a policy trained on the other five, with the board's 2-step hold): 36 of 38 instructions shown, median 0 steps after the label's start, worst 10 (the stairs, in one of Courtland's demos). Missed: one "arrived" and one final "left". 9 false-alarm steps, mostly a U-turn shown after Sam's DAgger walk had reached the door.

**DAgger:** the first policy (4 demos, `models/nav_model_v1_demos.json`) got stuck on "left" for the last 45 steps of Sam's 115-step correction walk, longer than any demo, so past anything it had seen. That walk's corrections are in the final policy. The U-turn instruction came after the DAgger walks: Sam's walk shows the follower doing the U-turn as two lefts with a pause, which a plain "left" invites.

**Graded runs** (what the phone showed vs when the walker turned): Sam got "U-turn" 5 steps and the final "left" 7 steps before turning. The volunteer got "U-turn" 7 steps and the final "left" 8 steps ahead, and "arrived" 6 steps before stopping at the door.

## Run it

```bash
source venv/bin/activate
python3 tools/deploy.py CampusNavigator/unoq/campus-navigator   # board on USB; prints the page's URL (port 7000)
# phone: http://<board IP on the hotspot>:7000

python CampusNavigator/pull_walks.py      # walks -> CampusNavigator/data/walks/ (board on USB)
python CampusNavigator/label_walks.py     # labels + figures/walks/<walk>.png; fix any _labels.json, rerun
python CampusNavigator/train_nav.py       # held-out report, figures/policy_held_out.png, writes nav_model.json
python3 tools/deploy.py CampusNavigator/unoq/campus-navigator   # ship nav_model.json
python CampusNavigator/notion_figures.py  # figures/notion/*.png and the numbers above
```

Over Wi-Fi instead of USB, for a board other than mine: `UNOQ_HOST=<ip> UNOQ_ALIAS=<name> python3 tools/deploy.py ...` (`UNOQ_ALIAS` keeps each board's SSH host key separate). If the matrix never shows OK after a deploy, the MPU-6050 can be stuck holding the I2C bus: unplug the board for 5 s.

**Network:** the board broadcasts its own Wi-Fi (Courtland's board: NetworkManager connection `gait-hotspot`, access-point mode, priority 40 so it wins at boot) and serves the page at **http://10.42.0.1:7000**. Phones join that network; nothing needs the internet. The plan was the iPhone's hotspot, but although the board joined it, neither the iPhone nor the Mac could reach the board on it. The Mac stays on campus Wi-Fi and reaches the board over USB. The page also works from GitHub Pages over MQTT (`ME193/Sam/nav`, broker.emqx.io) when the board has internet; that path wasn't used.

**Another rig (`python/mount.json`).** The walks were done on Courtland's UNO Q, running this code and my step net. His GY-521 sits with X up the shin, Y to the wearer's right and Z (component side) forward; mine has Y up, Z forward, X left. `mount.json` rotates every sample onto my axes as it arrives, takes off his IMU's offsets and gains, and puts back my board's small gyro offset (which the step net learned with), so the step net and the saved walks look like my rig. Measured 11/23 in three still poses:

| Pose | Raw reading (g) | After the correction (my axes) |
|---|---|---|
| lying flat, component side up | (−0.02, −0.05, +0.89), \|a\| 0.89 | (0, 0, 1.00) |
| on the leg, standing | (+1.06, −0.15, −0.05), \|a\| 1.07 | (0.10, 1.00, 0.10), \|a\| 1.01 |
| shin leaning forward | (+0.73, −0.15, −0.90), \|a\| 1.17 | (0.10, 0.69, −0.72), \|a\| 1.01 |

His gyro read +18.7 / +11.3 / −1.0 °/s lying still (mine: about −0.4 / +2.2 / +1.2). No `mount.json` = my own rig.

## Files

| File | What |
|---|---|
| `unoq/campus-navigator/` | the App Lab app. `sketch/` and `python/steps.py` + `steps_model.json` are copied unchanged from the wearable. |
| `…/python/nav.py` | heading, route features, the policy's forward pass (shared with training) |
| `…/python/mount.json` | maps another rig's IMU onto my axes (above) |
| `…/python/nav_model.json` | the deployed policy; `models/nav_model_v1_demos.json` is the first one (4 demos) |
| `…/python/main.py` | walks, the step net, the policy, DAgger corrections, the web page on port 7000, the MQTT mirror, the LED matrix |
| `…/python/web/index.html` | the phone page: Demonstrate / Navigate / Correct |
| `walks.py` | loads a walk, recomputes its features, builds its labels |
| `pull_walks.py`, `label_walks.py`, `train_nav.py` | as above (`train_nav.py` never trains on Navigate-mode runs: those are tests) |
| `notion_figures.py` | the Notion page's figures, in `figures/notion/` |
| `data/walks/` | every walk: raw 100 Hz samples, the board's event log, and the labels (kept local, not on GitHub; the volunteer's walks are `VOL_…`) |

Walks on the board: `/app/data/walks/<PERSON>_<mode>_<time>.csv` holds every 100 Hz sample from the stand-still on. The matching `_events.jsonl` logs the start, "go", every step with its features and instruction, the taps, and the stop.

## Checks so far (2026-11-23, before any real walk)

- **Heading on the wearable's old `walk_turns` data** (180° turnarounds every 5–6 steps): SL's and MAYA's turnarounds measure 157–201°. The turn rule finds 9 / 7 / 9 / 8 / 6 turns for BANJO / DHRUV / MAYA / RUBYA / SL against roughly 11 / 8.5 / 8 / 5+ / 5. Those three walkers kept spinning the same way, which is harder than a real route's long straight stretches. The shin-only step net counts within 0–4 steps of the taps (e.g. 53 vs 53, 59 vs 55).
- **`main.py` in a simulation** (a fake Bridge and clock, SL's stand-still followed by the walk with turns): the page and `/state` are served over HTTP, and commands arrive. Calibration waits for stillness, and the demo and DAgger walks save. Live features equal the offline recomputation from the saved CSV, with heading within 0.16° (CSV rounding).
- **Training on 4 synthetic route walks** (two stride lengths): held out, every instruction shown 0–2 steps after its labeled start, nothing missed. numpy vs PyTorch 8e-7. Training takes 14 s.
- **On the board (11/23, Courtland's):** IMU found on `Wire` at 0x68, 100 Hz; the page reached from phones on the board's own Wi-Fi; left turns come out positive in every walk (the route's lefts all read +, its first right −). My own board still reports `IMU: not found` (its wiring).
