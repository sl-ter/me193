#!/usr/bin/env python3
"""Figures for the Notion page, from the saved walks and the deployed policy.

    python CampusNavigator/notion_figures.py      # -> figures/notion/*.png, and prints the numbers

1. system.png        how it works: the board live, and the laptop training
2. route_map.png     every training walk's dead-reckoned path, coloured by instruction
3. labels.png        one demo walk: heading, Stairs taps, and the labels worked out from them
4. dagger.png        what the first policy showed on a DAgger walk, the corrections, and the final policy
5. held_out.png      each walk judged by a policy trained without it (leave one walk out)
6. graded_runs.png   the two graded runs and the one failed test run: what the phone showed vs the turns made

Instruction colours are the data-viz reference palette's first five categorical
slots in order (validated: CVD dE >= 11.8 between neighbours), straight in gray.
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch  # noqa: E402

import train_nav as T  # noqa: E402
import walks as W  # noqa: E402
from walks import nav  # noqa: E402

OUT = W.FIG_DIR / "notion"
COLORS = {"straight": "#d4d6da", "left": "#257de0", "right": "#f47230", "stairs": "#00b894",
          "arrived": "#f2a600", "uturn": "#ee7fac"}
NAMES = {"straight": "straight", "left": "left", "right": "right", "stairs": "stairs",
         "arrived": "arrived", "uturn": "U-turn"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
V1_PATH = W.HERE / "models" / "nav_model_v1_demos.json"
DAGGER = "SL_dagger_20261123-133442"
EXAMPLE = "SL_demo_20261123-131656"
GRADED = [("SL_nav_20261123-140530", "Graded run 1: Sam (knows the way)"),
          ("VOL_nav_20261123-141056", "Graded run 2: a volunteer (didn't know the way)"),
          ("CD_nav_20261123-140021", "Test run that failed: Courtland (whole route ~50° off)")]

plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#999999", "axes.labelcolor": INK,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.titlesize": 11,
                     "axes.titleweight": "bold", "axes.titlelocation": "left"})


def runs(seq):
    """[(name, first index, last index)] of each unbroken run, 0-based."""
    out = []
    for i, a in enumerate(seq):
        if out and out[-1][0] == a:
            out[-1][2] = i
        else:
            out.append([a, i, i])
    return out


def band(ax, y, seq, h=0.8, label_min=5):
    """One timeline row: a bar per run of the same instruction, named when wide enough."""
    for a, i, j in runs(seq):
        if a is None:
            continue
        ax.barh(y, j - i + 1, left=i + 0.5, height=h, color=COLORS[a], edgecolor="white", linewidth=1.5)
        if a != "straight" and j - i + 1 >= label_min:
            ax.text((i + j) / 2 + 1, y, NAMES[a], ha="center", va="center", fontsize=8.5, color=INK)


def legend(ax, actions=nav.ACTIONS, **kw):
    ax.legend(handles=[Patch(color=COLORS[a], label=NAMES[a]) for a in actions],
              ncol=len(actions), frameon=False, fontsize=9, **kw)


def tidy(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def names(y):
    return [nav.ACTIONS[k] for k in y]


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, dpi=150, facecolor="white")
    plt.close(fig)
    print("  wrote", OUT / name)


# ---- 1. system ---------------------------------------------------------------

def system():
    fig, ax = plt.subplots(figsize=(13, 6.6))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 6.6)
    ax.axis("off")

    def box(x, y, w, h, title, body, fill="#f3f4f6"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                    facecolor=fill, edgecolor="#9aa0a6", linewidth=1))
        ax.text(x + 0.12, y + h - 0.14, title, ha="left", va="top", fontsize=10, fontweight="bold", color=INK)
        ax.text(x + 0.12, y + h - 0.47, body, ha="left", va="top", fontsize=8.6, color=INK2, linespacing=1.35)

    def arrow(x0, y0, x1, y1, text=None, ty=0.12):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=12,
                                     color="#555555", linewidth=1.2, shrinkA=0, shrinkB=0))
        if text:
            ax.text((x0 + x1) / 2, (y0 + y1) / 2 + ty, text, ha="center", va="bottom", fontsize=8, color=INK2)

    ax.text(0.05, 6.45, "On the board, live (every step)", fontsize=11, fontweight="bold", color=INK, va="top")
    box(0.05, 4.0, 2.0, 2.0, "Shin IMU", "GY-521 (MPU-6050)\non the right shin\n100 Hz, 3 accel + 3 gyro\n\nmount.json turns this\nrig's axes into mine")
    box(2.6, 5.0, 2.45, 1.05, "Step net", "1D CNN from my step\ncounter, shin only (~1.3 s late)")
    box(2.6, 3.65, 2.45, 1.05, "Heading", "gyro turn about gravity,\nzeroed in a 2 s stand-still")
    box(5.6, 3.65, 2.6, 2.4, "Route features", "at each step, 6 numbers:\nsteps so far\nheading since the start\nx, y (dead reckoning)\nsteps since the last turn\nturns so far", fill="#eef4fc")
    box(8.75, 3.65, 2.0, 2.4, "Policy", "MLP 6 → 32 → 32 → 6\nsoftmax over the 6\ninstructions\n\nnew instruction must\nwin 2 steps in a row")
    box(11.25, 3.65, 1.7, 2.4, "Phone + LEDs", "page from the board\n(its own Wi-Fi)\nspoken aloud\n\nLED matrix arrow")
    arrow(2.05, 5.5, 2.6, 5.5)
    arrow(2.05, 4.2, 2.6, 4.2)
    arrow(5.05, 5.5, 5.6, 5.3, "a step")
    arrow(5.05, 4.2, 5.6, 4.4, "degrees", ty=-0.32)
    arrow(8.2, 4.85, 8.75, 4.85)
    arrow(10.75, 4.85, 11.25, 4.85)

    ax.plot([0.05, 12.95], [3.25, 3.25], color=GRID, linewidth=1)
    ax.text(0.05, 3.1, "On the laptop, training (behavior cloning + DAgger)", fontsize=11, fontweight="bold", color=INK, va="top")
    box(0.05, 0.6, 2.3, 2.05, "Demonstrate", "walk the route\n(no labelling on the go)\n\ntap Stairs at the\ntop and the bottom")
    box(2.85, 0.6, 2.5, 2.05, "Label afterwards", "turns found in the heading\n→ left / right / U-turn\nfrom 7 steps before\nStairs taps → stairs\nlast steps → arrived")
    box(5.85, 0.6, 2.3, 2.05, "Correct the data", "fix or drop labels by\nhand in <walk>_labels.json\n(1 bad demo excluded,\nDAgger gaps filled)", fill="#fff7e6")
    box(8.65, 0.6, 2.1, 2.05, "Train (PyTorch)", "each walk replayed 40×:\nstride 0.8–1.25×,\nturns ±8 %, gyro drift\n\nexport → numpy on\nthe board")
    box(11.25, 0.6, 1.7, 2.05, "DAgger", "policy guides,\nexpert taps the right\ninstruction when it's\nwrong → new labels", fill="#fdeef4")
    arrow(2.35, 1.6, 2.85, 1.6)
    arrow(5.35, 1.6, 5.85, 1.6)
    arrow(8.15, 1.6, 8.65, 1.6)
    arrow(10.75, 1.6, 11.25, 1.6)
    ax.add_patch(FancyArrowPatch((12.1, 0.6), (7.0, 0.6), connectionstyle="arc3,rad=-0.22", arrowstyle="-|>",
                                 mutation_scale=12, color="#c2185b", linewidth=1.2))
    ax.text(9.55, -0.25, "corrected walks join the data; retrain", ha="center", fontsize=8.5, color="#c2185b")
    ax.add_patch(FancyArrowPatch((9.75, 2.65), (9.75, 3.65), arrowstyle="-|>", mutation_scale=12,
                                 color="#555555", linewidth=1.2, linestyle="--"))
    ax.text(9.85, 3.1, "deploy weights", fontsize=8, color=INK2, va="center")
    ax.set_ylim(-0.45, 6.6)
    fig.tight_layout()
    save(fig, "1_system.png")


# ---- 2. route map ------------------------------------------------------------

def route_map(walk_list):
    fig, ax = plt.subplots(figsize=(8.6, 7.4))
    for w in walk_list:
        f = T.route_features(w["H"])
        ax.plot(f[:, 3], f[:, 2], color="#bbbbbb", linewidth=0.8, zorder=1)
        for k, a in enumerate(nav.ACTIONS):
            m = w["y"] == k
            ax.scatter(f[m, 3], f[m, 2], s=11, color=COLORS[a], zorder=2, linewidths=0)
    ref = next(w for w in walk_list if w["name"] == EXAMPLE)
    f = T.route_features(ref["H"])
    notes = {"right": ("1. turn right", (7, 7)), "stairs": ("3. stairs down\n(curving left)", (-41, 29)),
             "uturn": ("4. U-turn left\nat the bottom", (7, 28)), "arrived": ("6. Nolop", (-7, 39))}
    lefts = 0
    for a, i, j in runs(names(ref["y"])):
        if a == "straight":
            continue
        if a == "left":
            lefts += 1
            text, pos = ("2. left into the\nstairwell", (-41, 3)) if lefts == 1 else ("5. left", (7, 21))
        else:
            text, pos = notes[a]
        ax.annotate(text, (f[i, 3], f[i, 2]), xytext=pos, textcoords="data", fontsize=9, color=INK,
                    arrowprops={"arrowstyle": "-", "color": INK2, "linewidth": 0.9})
    ax.text(0.99, 0.01, "annotated on one of Sam's demos; each walk drifts a little\n"
            "(gyro heading, every step counted as one step length)", transform=ax.transAxes,
            ha="right", va="bottom", fontsize=8, color=INK2)
    ax.plot([0], [0], marker="^", color=INK, markersize=11, linestyle="none")
    ax.annotate("start (same spot, same facing,\n2 s stand-still)", (0, 0), xytext=(8, -26),
                textcoords="offset points", fontsize=9, color=INK)
    ax.set_aspect("equal", "datalim")
    ax.set_xlim(10, -52)
    ax.set_ylim(-8, 42)
    ax.set_xlabel("left of the start (steps)")
    ax.set_ylabel("ahead of the start (steps)")
    ax.set_title(f"The route, dead-reckoned from steps + heading ({len(walk_list)} training walks)")
    ax.grid(color=GRID, linewidth=0.6)
    tidy(ax)
    legend(ax, loc="upper left", bbox_to_anchor=(0, -0.08))
    fig.tight_layout()
    save(fig, "2_route_map.png")


# ---- 3. labels ---------------------------------------------------------------

def labels_example():
    w = W.load(EXAMPLE)
    y = names(W.labels(w))
    h = w["step_heading"]
    n = w["n"]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 5.2), sharex=True, gridspec_kw={"height_ratios": [4, 1]})
    a1.plot(np.arange(1, n + 1), h, color=INK, linewidth=1.6)
    for i, j, deg in W.find_turns(h):
        a1.axvspan(i + 0.5, j + 1.5, color="#e8e8e8", zorder=0)
        a1.text((i + j) / 2 + 1, 0.97, f"{deg:+.0f}°", ha="center", va="top", fontsize=8.5, color=INK2,
                transform=a1.get_xaxis_transform())
    for e in w["events"]:
        if e["type"] == "tap":
            a1.axvline(e["n"] + 0.5, color=COLORS["stairs"], linewidth=1.5, linestyle="--")
            top = e["what"] == "stairs_on"
            a1.text(e["n"] + (1 if top else 0), 0.62, "Stairs tap\n(" + ("top" if top else "bottom") + ")",
                    fontsize=8, color=INK2, va="bottom", ha="left" if top else "right",
                    transform=a1.get_xaxis_transform())
    a1.set_ylabel("heading since the start (°)\n+ = left")
    a1.set_title("Labels come from what the walker did, worked out after the walk")
    a1.grid(color=GRID, linewidth=0.6)
    tidy(a1)
    band(a2, 0, y)
    a2.set_yticks([0], ["label"])
    a2.set_xlabel("step")
    a2.set_xlim(0.5, n + 0.5)
    tidy(a2)
    legend(a2, loc="upper left", bbox_to_anchor=(0, -0.9))
    a1.text(0.99, 0.04, "grey spans: turns found in the heading. Each becomes left / right / U-turn\n"
            "from 7 steps before it starts (warning), stairs run from tap to tap.",
            transform=a1.transAxes, ha="right", fontsize=8.5, color=INK2)
    fig.tight_layout()
    save(fig, "3_labels.png")


# ---- 4. DAgger ---------------------------------------------------------------

def dagger(final):
    w = W.load(DAGGER)
    n = w["n"]
    live = [e.get("corrected") or e.get("shown") for e in w["steps"]]
    v1_only = [e.get("shown") for e in w["steps"]]
    y = names(W.labels(w))
    fin = [nav.ACTIONS[k] for k in T.shown(np.argmax(T.policy_from(final)(T.route_features(w["step_heading"])), axis=1))]
    rows = [("policy v1 alone\n(4 demos, live)", v1_only), ("phone showed\n(v1 + corrections)", live),
            ("training labels", y), ("final policy\n(trained incl. this walk)", fin)]
    fig, ax = plt.subplots(figsize=(11, 3.9))
    for r, (_, seq) in enumerate(rows):
        band(ax, len(rows) - 1 - r, seq)
    for e in w["events"]:
        if e["type"] == "correct":
            ax.plot(e["n"] + 1, len(rows) - 2 + 0.52, marker="v", color=INK, markersize=6)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows][::-1], fontsize=9)
    ax.set_xlim(0.5, n + 0.5)
    ax.set_xlabel("step  (▼ = the expert tapped a correction)")
    ax.set_title(f"DAgger: Sam's correction walk ({n} steps, longer than any demo)")
    tidy(ax)
    legend(ax, loc="upper left", bbox_to_anchor=(0, -0.28))
    fig.tight_layout()
    save(fig, "4_dagger.png")


# ---- 5. held out -------------------------------------------------------------

def held_out(walk_list):
    results = []
    for i, w in enumerate(walk_list):
        rng = np.random.default_rng(T.SEED)
        spec, *_ = T.fit(*T.dataset(walk_list[:i] + walk_list[i + 1:], rng))
        results.append(T.judge(w, spec))
    fig, axes = plt.subplots(len(walk_list), 1, figsize=(11, 1.25 * len(walk_list) + 1.1), squeeze=False)
    for ax, w, r in zip(axes[:, 0], walk_list, results):
        band(ax, 1, names(w["y"]))
        band(ax, 0, [nav.ACTIONS[k] for k in r["shown"]])
        ax.set_yticks([0, 1], ["policy", "label"], fontsize=9)
        ax.set_xlim(0.5, len(w["y"]) + 0.5)
        late = r["late_steps"]
        ax.set_title(f"{w['name'][:-16]} {w['name'][-6:]}: {len(r['segments']) - r['missed']} of "
                     f"{len(r['segments'])} instructions shown"
                     + (f", median {int(np.median(late))} steps after the label" if late else ""),
                     fontsize=9.5, fontweight="normal")
        tidy(ax)
    axes[-1, 0].set_xlabel("step")
    legend(axes[0, 0], loc="lower left", bbox_to_anchor=(0, 1.35))
    fig.suptitle("Held out: each walk replayed through a policy trained on the other five", x=0.01, ha="left",
                 fontweight="bold", fontsize=11)
    fig.tight_layout()
    save(fig, "5_held_out.png")
    return results


# ---- 6. graded runs ----------------------------------------------------------

def graded():
    fig, axes = plt.subplots(len(GRADED), 1, figsize=(11, 3.0 * len(GRADED)), squeeze=False)
    out = []
    for ax, (name, title) in zip(axes[:, 0], GRADED):
        w = W.load(name)
        n = w["n"]
        sh = [e.get("shown") for e in w["steps"]]
        h = w["step_heading"]
        lo, hi = min(h.min(), -120) - 30, max(h.max(), 380) + 40
        for a, i, j in runs(sh):
            ax.axvspan(i + 0.5, j + 1.5, color=COLORS[a], alpha=0.55 if a != "straight" else 0.35, linewidth=0)
            if a != "straight" and j - i + 1 >= 3:
                last = j == n - 1
                ax.text(n + 0.3 if last else (i + j) / 2 + 1, hi - 12, NAMES[a], ha="right" if last else "center",
                        va="top", fontsize=8.5, color=INK)
        ax.plot(np.arange(1, n + 1), h, color=INK, linewidth=1.6)
        ax.set_ylim(lo, hi)
        ax.set_xlim(0.5, n + 0.5)
        ax.set_ylabel("heading (°)")
        ax.set_title(f"{title}: {n} steps", fontsize=10)
        ax.grid(color="#ffffff", linewidth=0.6, alpha=0.6)
        tidy(ax)
        out.append((name, n, runs(sh)))
    axes[-1, 0].set_xlabel("step   (background = what the phone showed; line = which way the walker faced)")
    legend(axes[0, 0], loc="lower left", bbox_to_anchor=(0, 1.15))
    fig.tight_layout()
    save(fig, "6_graded_runs.png")
    return out


def main():
    walk_list = T.load_all()
    final = json.load(open(T.MODEL_PATH))
    print(f"{len(walk_list)} training walks; final policy trained {final['summary']['trained']}")
    system()
    route_map(walk_list)
    labels_example()
    dagger(final)
    res = held_out(walk_list)
    segs = [g for r in res for g in r["segments"]]
    late = [x for r in res for x in r["late_steps"]]
    print(f"held out: {len(segs) - sum(r['missed'] for r in res)} of {len(segs)} instructions shown, "
          f"median {np.median(late):.0f} steps after the label (max {max(late)}), "
          f"{sum(r['false_alarm_steps'] for r in res)} false-alarm steps")
    for r in res:
        print(f"  {r['walk']}: {r['step_acc']:.0%} of steps, missed: "
              f"{[g['action'] for g in r['segments'] if g['shown_from'] is None] or 'none'}")
    for name, n, rr in graded():
        print(f"  {name}: {n} steps: " + ", ".join(f"{NAMES[a]}@{i + 1}" for a, i, _ in rr if a != "straight"))


if __name__ == "__main__":
    main()
