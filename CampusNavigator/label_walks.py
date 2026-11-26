#!/usr/bin/env python3
"""Label the walks before training, and check them.

For each walk in data/walks/ (pull_walks.py copies them off the board):
- recompute its route features from the raw samples and check they match
  what the board logged live (the board and training must agree)
- write <walk>_labels.json from what the walker did (walks.py explains how),
  unless it already exists: that file is yours to correct
- print its label events by step number, and draw figures/walks/<walk>.png:
  heading per step and the dead-reckoned path, coloured by label

    python CampusNavigator/label_walks.py              # every walk
    python CampusNavigator/label_walks.py SL_demo_...  # just these
    python CampusNavigator/label_walks.py --redo ...   # rebuild labels, throwing away edits

Correcting a walk: open its _labels.json, move an event's from/to, change its
action, or delete it, then run this again to see the figure.
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import walks as W  # noqa: E402
from walks import nav  # noqa: E402

COLORS = {"straight": "#9aa0a6", "left": "#7a3db8", "right": "#c25e00", "stairs": "#00838f", "arrived": "#1f7a4d", "uturn": "#d81b60"}


def figure(w, y, doc):
    f = w["features"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5), gridspec_kw={"width_ratios": [3, 2]})
    steps = np.arange(1, w["n"] + 1)
    a1.plot(steps, f[:, 1], color="black", lw=1.2, label="heading (+ = left)")
    for k, act in enumerate(nav.ACTIONS):
        m = y == k
        if m.any() and act != "straight":
            a1.scatter(steps[m], f[m, 1], s=14, color=COLORS[act], label=act, zorder=3)
    turns = np.flatnonzero(np.diff(f[:, 5], prepend=0) > 0) + 1
    for t in turns:
        a1.axvline(t, color="#ccc", lw=0.8, zorder=0)
    for i, e in enumerate(doc["events"]):
        a1.annotate(str(i), (e["from"], f[e["from"] - 1, 1]), xytext=(0, 10), textcoords="offset points",
                    fontsize=8, color=COLORS[e["action"]], ha="center")
    a1.set_xlabel("step")
    a1.set_ylabel("heading since the start (deg)")
    a1.set_title(f"{w['name']}: {w['n']} steps, {int(f[-1, 5]) if len(f) else 0} turns found live (grey lines)",
                 fontsize=10)
    a1.legend(fontsize=8, loc="best")
    for k, act in enumerate(nav.ACTIONS):
        m = y == k
        a2.scatter(f[m, 3], f[m, 2], s=10, color=COLORS[act], label=act)
    a2.plot(f[:, 3], f[:, 2], color="#ddd", lw=0.8, zorder=0)
    a2.plot([0], [0], "k^", ms=9)
    for s in range(0, w["n"], 20):
        a2.annotate(str(s + 1), (f[s, 3], f[s, 2]), fontsize=7, color="#555")
    a2.set_aspect("equal", "datalim")
    a2.invert_xaxis()   # y (+ = left) drawn to the left
    a2.set_xlabel("left of the start (strides)")
    a2.set_ylabel("ahead of the start (strides)")
    a2.set_title("dead-reckoned path (start = triangle, facing up)", fontsize=10)
    fig.tight_layout()
    out = W.FIG_DIR / "walks" / f"{w['name']}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=110)
    plt.close(fig)
    return out


def main(args):
    redo = "--redo" in args
    names = [a for a in args if not a.startswith("--")] or W.walk_names()
    if not names:
        print(f"no walks in {W.DATA_DIR}: run pull_walks.py first")
    for name in names:
        w = W.load(name)
        if w["n"] == 0:
            print(f"{name}: no steps (stopped during the stand-still?), skipped")
            continue
        diff = np.abs(w["features"] - w["logged_features"]).max(axis=0)
        same = (diff[[0, 4, 5]] == 0).all() and diff[1] < 1.0
        print(f"\n{name} ({w['mode']}, {w['n']} steps): offline vs board features "
              f"{'match' if same else 'DIFFER'} (max diff per feature {np.round(diff, 2).tolist()})")
        doc = W.write_labels(w, redo=redo)
        if doc.get("exclude"):
            print(f"  EXCLUDED from training: {doc.get('why', '')}")
        y = W.labels(w, doc)
        for i, e in enumerate(doc["events"]):
            print(f"  [{i}] {e['action']:8s} steps {e['from']:4d}-{e['to']:<4d} {e.get('note', '')}")
        counts = {a: int((y == k).sum()) for k, a in enumerate(nav.ACTIONS)}
        print("  steps per label:", counts)
        print("  figure:", figure(w, y, doc))


if __name__ == "__main__":
    main(sys.argv[1:])
