"""Shared by label_walks.py and train_nav.py: loading a walk off the board,
recomputing its route features from the raw samples, and its labels (the
instruction that should have been shown at each step).

Labels come from what the walker did, not from tapping during the walk:
- demo walks: each turn in the heading (worked out afterwards, so it can look
  ahead) becomes LEFT/RIGHT from LEAD steps before it starts to its end, but
  no sooner than GAP steps after the last turn (the
  first step is measured from the start's facing, so a turn made before it
  counts too); the two Stairs taps become STAIRS (from LEAD steps before the
  first tap to the second, but after a turn that leads to the stairs: "left",
  then "stairs"); the last steps are ARRIVED; everything else is STRAIGHT.
- any walk: a LEFT/RIGHT over a turn of more than UTURN_DEG becomes UTURN
  (applied in labels(), from the heading, so DAgger walks get it too).
- dagger walks: the instruction the policy showed (the expert let it stand),
  except where the expert tapped a correction.
Either way they go into <walk>_labels.json as a short list of events, which
you can edit by hand before training (label_walks.py prints them by step
number). Later events win over earlier ones. "exclude": true in that file
keeps a walk out of training (a bad walk stays on disk, but isn't learned from).
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
APP_PY = HERE / "unoq" / "campus-navigator" / "python"
sys.path.insert(0, str(APP_PY))
import nav  # noqa: E402

DATA_DIR = HERE / "data" / "walks"
FIG_DIR = HERE / "figures"
BOARD_DATA_DIR = "/home/arduino/ArduinoApps/campus-navigator/data/walks"

LEAD = 7            # steps of warning before a turn or the stairs (~2 of them are eaten by the step net's delay)
ARRIVE = 4          # the last steps are "arrived"
CORRECT_STEPS = 4   # must match main.py: a correction covers the tapped step and the next CORRECT_STEPS
TURN_STEP_DEG = 8   # a step whose heading moved more than this (vs the step before) is part of a turn
UTURN_DEG = 135     # a turn bigger than this is a U-turn ("left" alone would send you 90 deg)
UTURN_PAUSE = 4     # ...counting two same-way turns this few steps apart as one (a hesitant U-turn)
GAP = 4             # a turn's warning starts at least this many steps after the last turn ends, so
                    # "straight" shows in between (the board's 2-step hold needs room to show it)


def walk_names():
    return sorted(p.name[:-len("_events.jsonl")] for p in DATA_DIR.glob("*_events.jsonl"))


def load(name):
    """One walk: its samples, events, the board's per-step log, and the
    features recomputed from the raw samples."""
    raw = np.loadtxt(DATA_DIR / f"{name}.csv", delimiter=",", comments="#", skiprows=3, ndmin=2)
    seqs, imu = raw[:, 0].astype(int), raw[:, 2:8]
    events = [json.loads(line) for line in open(DATA_DIR / f"{name}_events.jsonl") if line.strip()]
    start = next(e for e in events if e["type"] == "start")
    go = next((e for e in events if e["type"] == "go"), None)
    steps = [e for e in events if e["type"] == "step"]
    w = {"name": name, "mode": start["mode"], "person": start["person"], "events": events,
         "steps": steps, "n": len(steps)}
    if go is None or not steps:
        w["features"] = np.zeros((0, len(nav.FEATURES)))
        return w
    i0 = int(np.searchsorted(seqs, go["calib_from"]))
    calib_n = int(np.searchsorted(seqs, go["seq"])) - i0
    heading = nav.headings(imu[i0:], calib_n)
    step_idx = np.searchsorted(seqs, [e["seq"] for e in steps]) - i0
    w["heading_samples"] = heading
    w["features"] = nav.step_features(heading, step_idx)
    w["logged_features"] = np.array([e["f"] for e in steps])
    w["step_heading"] = w["features"][:, 1]
    return w


def find_turns(h):
    """[(first step, last step, degrees)] of each turn in a walk's per-step
    heading, 0-based. The first step is measured from the start's facing (0)."""
    n = len(h)
    turning = np.abs(np.diff(h, prepend=0.0)) > TURN_STEP_DEG
    out, i = [], 0
    while i < n:
        if turning[i]:
            j = i
            while j + 1 < n and turning[j + 1]:
                j += 1
            before, after = (h[i - 1] if i else 0.0), h[min(j + 1, n - 1)]
            if abs(after - before) > nav.TURN_DEG:
                out.append((i, j, after - before))
            i = j + 1
        else:
            i += 1
    return out


def auto_events(w):
    """Labels worked out from the walk (see the module docstring). Step
    numbers are 1-based, as the page and the board's log count them."""
    n = w["n"]
    ev = []
    if w["mode"] == "demo":
        for i, j, deg in find_turns(w["step_heading"]):
            start = max(1, i + 1 - LEAD)
            if ev:
                start = min(max(start, ev[-1]["to"] + GAP + 1), i + 1)
            ev.append({"action": "left" if deg > 0 else "right", "from": start, "to": j + 1,
                       "note": f"turn {deg:+.0f} deg at steps {i + 1}-{j + 1}"})
        taps = [e for e in w["events"] if e["type"] == "tap" and e["what"].startswith("stairs")]
        turns = list(ev)
        for on, off in zip(taps[::2], taps[1::2] + [None]):
            start = max(1, on["n"] + 1 - LEAD)
            for t in turns:
                if start <= t["to"] and t["from"] <= on["n"]:
                    start = min(t["to"] + 1, on["n"] + 1)
            ev.append({"action": "stairs", "from": start,
                       "to": off["n"] if off else n, "note": "Stairs taps"})
    else:
        for e in w["events"]:
            if e["type"] == "correct":
                ev.append({"action": e["action"], "from": max(e["n"], 1),
                           "to": e["n"] + CORRECT_STEPS, "note": "expert correction"})
    ev.append({"action": "arrived", "from": max(1, n - ARRIVE + 1), "to": n, "note": "end of the walk"})
    return ev


def labels_path(name):
    return DATA_DIR / f"{name}_labels.json"


def write_labels(w, redo=False):
    """Writes <walk>_labels.json unless it exists (it may have been edited)."""
    p = labels_path(w["name"])
    if p.exists() and not redo:
        return json.load(open(p))
    doc = {"walk": w["name"], "mode": w["mode"], "steps": w["n"],
           "how": "events apply in order over the base (demo: straight; dagger: what the policy showed); "
                  "steps are 1-based; edit freely, then run train_nav.py",
           "events": auto_events(w)}
    with open(p, "w") as f:
        json.dump(doc, f, indent=1)
    return doc


def labels(w, doc=None):
    """(n,) action indices, one per step."""
    doc = doc or json.load(open(labels_path(w["name"])))
    if w["mode"] == "demo":
        y = np.full(w["n"], nav.ACTIONS.index("straight"))
    else:
        y = np.array([nav.ACTIONS.index(e.get("shown") or "straight") for e in w["steps"]])
    for e in doc["events"]:
        y[max(e["from"], 1) - 1:min(e["to"], w["n"])] = nav.ACTIONS.index(e["action"])
    turn_ids = (nav.ACTIONS.index("left"), nav.ACTIONS.index("right"))
    merged = []
    for i, j, deg in find_turns(w["step_heading"]):
        if merged and i - merged[-1][1] <= UTURN_PAUSE and deg * merged[-1][2] > 0:
            merged[-1] = (merged[-1][0], j, merged[-1][2] + deg)
        else:
            merged.append((i, j, deg))
    for i, j, deg in merged:
        if abs(deg) > UTURN_DEG:
            # the whole unbroken run of left/right that overlaps the U-turn,
            # so no stray "left" is left over just after it
            for k in range(max(0, i - LEAD), j + 1):
                if y[k] in turn_ids:
                    a, e = k, k
                    while a > 0 and y[a - 1] == y[k]:
                        a -= 1
                    while e + 1 < len(y) and y[e + 1] == y[k]:
                        e += 1
                    y[a:e + 1] = nav.ACTIONS.index("uturn")
    return y
