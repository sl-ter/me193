# Campus navigator — 11/23

A walking guide to Nolop that uses **no GPS and no Wi-Fi positioning**. It is built on the [activity wearable](../ActivityWearable/README.md): the same UNO Q and MPU-6050 on the right shin, and the same step-counting neural net. A small policy network, **behavior-cloned** from a handful of walks, tells the wearer what to do next: straight, left, right, stairs, or arrived. The assignment: build on the step counter; use at most 10 full walks, DAgger corrections included; train on both partners' data; and provide a UI for training, navigating and DAgger correction.

Status (2026-11-23): code written and tested in simulation (below). No real walks yet.

## How it works

**One route, from a fixed start.** An IMU only measures changes (steps taken, degrees turned), never where you are. So every walk starts at the same spot, facing the same way, and everything is measured from there. Ten demonstrations can only teach the states they visit, which is one route. Guiding someone from anywhere in the building would need landmarks, which is what the camera would be for.

**At every step** the board computes six numbers (`nav.py`, shared by the board and training):

| Feature | From |
|---|---|
| steps since the start | the wearable's step net (`steps.py`), shin only. The phone is the screen now, not a sensor; the net was trained with the phone missing 30% of the time. |
| heading since the start (+ = left) | the gyro's rotation about gravity, integrated. The 2 s stand-still at the start gives the gyro's zero and the direction of gravity. Gravity is then carried along by the gyro and pulled back toward the accelerometer whenever the shin isn't accelerating. There's no magnetometer, so there's no compass. |
| x, y (strides) | dead reckoning: each step moves one stride along the heading |
| steps since the last turn, turns so far | a turn = the heading settles more than 50° from the last settled heading |

**The policy** is a 6 → 32 → 32 → 5 MLP, trained in PyTorch (`train_nav.py`) and run on the board in numpy. A new instruction must win 2 steps in a row before it shows. The phone speaks it aloud, and the LED matrix shows an arrow.

**Labels without labeling during the walk.** The demonstrator just walks; the only live taps are Stairs at the top and at the bottom. Afterwards, `label_walks.py` works out the instructions from what the walker did:
- each turn in the heading becomes LEFT/RIGHT from 7 steps before it starts. That's about 3 m of warning after the step net's ~1.3 s delay and the 2-step hold.
- the two Stairs taps become STAIRS
- the last steps become ARRIVED

These go into a short, editable `<walk>_labels.json` per walk. This is the data correction before training.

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

## Run it

```bash
source venv/bin/activate
python3 tools/deploy.py CampusNavigator/unoq/campus-navigator   # board on USB; prints the page's URL (port 7000)
# phone: http://<board IP on the hotspot>:7000

python CampusNavigator/pull_walks.py      # walks -> CampusNavigator/data/walks/ (board on USB)
python CampusNavigator/label_walks.py     # labels + figures/walks/<walk>.png; fix any _labels.json, rerun
python CampusNavigator/train_nav.py       # held-out report, figures/policy_held_out.png, writes nav_model.json
python3 tools/deploy.py CampusNavigator/unoq/campus-navigator   # ship nav_model.json
```

**Network:** the board joins the iPhone's hotspot (Maximize Compatibility on) and serves the page itself, so no campus Wi-Fi or internet is needed. If port 7000 isn't reachable, the same page works from GitHub Pages over MQTT (`ME193/Sam/nav`, through broker.emqx.io), using the hotspot's cellular data. That needs this folder pushed.

## Files

| File | What |
|---|---|
| `unoq/campus-navigator/` | the App Lab app. `sketch/` and `python/steps.py` + `steps_model.json` are copied unchanged from the wearable. |
| `…/python/nav.py` | heading, route features, the policy's forward pass (shared with training) |
| `…/python/main.py` | walks, the step net, the policy, DAgger corrections, the web page on port 7000, the MQTT mirror, the LED matrix |
| `…/python/web/index.html` | the phone page: Demonstrate / Navigate / Correct |
| `walks.py` | loads a walk, recomputes its features, builds its labels |
| `pull_walks.py`, `label_walks.py`, `train_nav.py` | as above |

Walks on the board: `/app/data/walks/<PERSON>_<mode>_<time>.csv` holds every 100 Hz sample from the stand-still on. The matching `_events.jsonl` logs the start, "go", every step with its features and instruction, the taps, and the stop.

## Checks so far (2026-11-23, before any real walk)

- **Heading on the wearable's old `walk_turns` data** (180° turnarounds every 5–6 steps): SL's and MAYA's turnarounds measure 157–201°. The turn rule finds 9 / 7 / 9 / 8 / 6 turns for BANJO / DHRUV / MAYA / RUBYA / SL against roughly 11 / 8.5 / 8 / 5+ / 5. Those three walkers kept spinning the same way, which is harder than a real route's long straight stretches. The shin-only step net counts within 0–4 steps of the taps (e.g. 53 vs 53, 59 vs 55).
- **`main.py` in a simulation** (a fake Bridge and clock, SL's stand-still followed by the walk with turns): the page and `/state` are served over HTTP, and commands arrive. Calibration waits for stillness, and the demo and DAgger walks save. Live features equal the offline recomputation from the saved CSV, with heading within 0.16° (CSV rounding).
- **Training on 4 synthetic route walks** (two stride lengths): held out, every instruction shown 0–2 steps after its labeled start, nothing missed. numpy vs PyTorch 8e-7. Training takes 14 s.
- **Still to check on the board:** IMU found (it said `not found` on 11/03); port 7000 reachable from the phone over the hotspot; turning left in place makes the heading go **up**.
