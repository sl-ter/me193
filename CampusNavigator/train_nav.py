#!/usr/bin/env python3
"""Train the navigation policy by behavior cloning, and export it for the board.

The policy is a small MLP: the 6 route features at a step (nav.FEATURES) ->
which of the 5 instructions (nav.ACTIONS) to show. Training pairs come from
the walks' labels (label_walks.py writes them; correct them there first).

Few walks (the assignment allows 10, DAgger ones included), so each walk is
also replayed COPIES times with what changes between people and days:
- stride: the same route in 0.8-1.25x as many steps (the heading per step is
  resampled, so turns come proportionally earlier or later)
- turn size: heading x0.92-1.08 (a turn isn't exactly 90 deg twice)
- gyro drift: up to +-0.15 deg per step, plus 3 deg of noise per step
and nav.Route is re-run on that, so turns found and steps since the last turn
change the way they would live.

Reports leave-one-walk-out (each walk judged by a policy trained without it,
with the board's 2-step hold), then trains on every walk and writes
unoq/campus-navigator/python/nav_model.json.

    python CampusNavigator/train_nav.py
"""
import json
import sys
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402

import walks as W  # noqa: E402
from walks import nav  # noqa: E402

SEED = 0
HIDDEN = 32
ITERS = 1500
LR = 3e-3
COPIES = 40
SCALE = (0.8, 1.25)
GAIN = (0.92, 1.08)
DRIFT_DEG_PER_STEP = 0.15
NOISE_DEG = 3.0
HOLD_STEPS = 2              # must match main.py
MODEL_PATH = W.APP_PY / "nav_model.json"
RESULTS_PATH = W.FIG_DIR / "nav_results.json"
COLORS = {"straight": "#c9ccd1", "left": "#7a3db8", "right": "#c25e00", "stairs": "#00838f", "arrived": "#1f7a4d", "uturn": "#d81b60"}


def route_features(H):
    r = nav.Route()
    return np.array([r.step(h) for h in H], dtype=float)


def augment(H, y, rng):
    m = max(2, int(round(len(H) * rng.uniform(*SCALE))))
    pos = np.linspace(0, len(H) - 1, m)
    H2 = np.interp(pos, np.arange(len(H)), H) * rng.uniform(*GAIN)
    H2 = H2 + rng.uniform(-DRIFT_DEG_PER_STEP, DRIFT_DEG_PER_STEP) * np.arange(m) + rng.normal(0, NOISE_DEG, m)
    return H2, y[np.round(pos).astype(int)]


def dataset(walk_list, rng):
    X, Y = [], []
    for w in walk_list:
        X.append(route_features(w["H"]))
        Y.append(w["y"])
        for _ in range(COPIES):
            H2, y2 = augment(w["H"], w["y"], rng)
            X.append(route_features(H2))
            Y.append(y2)
    return np.vstack(X), np.concatenate(Y)


def fit(X, Y, seed=SEED):
    torch.manual_seed(seed)
    mean, std = X.mean(axis=0), X.std(axis=0) + 1e-6
    xt = torch.tensor((X - mean) / std, dtype=torch.float32)
    yt = torch.tensor(Y, dtype=torch.long)
    k = len(nav.ACTIONS)
    counts = np.bincount(Y, minlength=k).astype(float)
    weight = np.where(counts > 0, np.sqrt(counts.sum() / (k * np.maximum(counts, 1))), 0.0)
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], HIDDEN), torch.nn.ReLU(),
                              torch.nn.Linear(HIDDEN, HIDDEN), torch.nn.ReLU(),
                              torch.nn.Linear(HIDDEN, k))
    opt = torch.optim.Adam(net.parameters(), lr=LR)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, ITERS)
    loss_fn = torch.nn.CrossEntropyLoss(weight=torch.tensor(weight, dtype=torch.float32))
    for _ in range(ITERS):
        opt.zero_grad()
        loss = loss_fn(net(xt), yt)
        loss.backward()
        opt.step()
        sched.step()
    layers = [m for m in net if isinstance(m, torch.nn.Linear)]
    spec = {"features": nav.FEATURES, "actions": nav.ACTIONS, "mean": mean.tolist(), "std": std.tolist(),
            "layers": [{"w": l.weight.detach().numpy().tolist(), "b": l.bias.detach().numpy().tolist()}
                       for l in layers]}
    return spec, net, mean, std, loss.item()


def policy_from(spec):
    p = nav.Policy.__new__(nav.Policy)
    p.spec, p.mean, p.std = spec, np.array(spec["mean"]), np.array(spec["std"])
    p.layers = [(np.array(l["w"]), np.array(l["b"])) for l in spec["layers"]]
    return p


def shown(raw):
    """The board's hold: a new instruction shows once it wins HOLD_STEPS steps in a row."""
    out, cur, pend, n = [], None, None, 0
    for a in raw:
        if cur is None or a == cur:
            cur, pend, n = a, None, 0
        elif a == pend:
            n += 1
            if n >= HOLD_STEPS:
                cur, pend, n = a, None, 0
        else:
            pend, n = a, 1
        out.append(cur)
    return np.array(out)


def segments(y):
    """Runs of the same non-straight label: [(action, first step, last step)], 0-based."""
    out, i = [], 0
    straight = nav.ACTIONS.index("straight")
    while i < len(y):
        j = i
        while j + 1 < len(y) and y[j + 1] == y[i]:
            j += 1
        if y[i] != straight:
            out.append((int(y[i]), i, j))
        i = j + 1
    return out


def judge(w, spec):
    """How a policy does on one walk it didn't train on."""
    s = shown(np.argmax(policy_from(spec)(route_features(w["H"])), axis=1))
    y = w["y"]
    segs = []
    for a, i, j in segments(y):
        hit = np.flatnonzero(s[i:j + 1] == a)
        segs.append({"action": nav.ACTIONS[a], "labelled": [i + 1, j + 1],
                     "shown_from": int(i + hit[0] + 1) if len(hit) else None})
    straight = nav.ACTIONS.index("straight")
    near = np.zeros(len(y), bool)
    for _, i, j in segments(y):
        near[max(0, i - 3):j + 4] = True
    false_alarm = int(((s != straight) & (y == straight) & ~near).sum())
    return {"walk": w["name"], "steps": len(y), "step_acc": round(float((s == y).mean()), 3),
            "missed": sum(g["shown_from"] is None for g in segs),
            "late_steps": [g["shown_from"] - g["labelled"][0] for g in segs if g["shown_from"]],
            "false_alarm_steps": false_alarm, "segments": segs, "shown": s.tolist()}


def figure(walk_list, results, path):
    fig, axes = plt.subplots(len(walk_list), 1, figsize=(11, 1.3 * len(walk_list) + 0.8), squeeze=False)
    for ax, w, r in zip(axes[:, 0], walk_list, results):
        for row, seq in ((1, w["y"]), (0, np.array(r["shown"]))):
            for k, a in enumerate(nav.ACTIONS):
                m = np.flatnonzero(seq == k) + 1
                ax.bar(m, 0.8, bottom=row, width=1.0, color=COLORS[a], label=a if row == 1 else None)
        ax.set_yticks([0.4, 1.4], ["policy", "label"])
        ax.set_xlim(0.5, len(w["y"]) + 0.5)
        ax.set_title(f"{w['name']} (held out): {r['step_acc']:.0%} of steps, {r['missed']} missed, "
                     f"{r['false_alarm_steps']} false-alarm steps", fontsize=9, loc="left")
    axes[0, 0].legend(ncol=5, fontsize=8, loc="lower right", bbox_to_anchor=(1, 1.25))
    axes[-1, 0].set_xlabel("step")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=110)
    plt.close(fig)


def load_all():
    out = []
    for name in W.walk_names():
        w = W.load(name)
        if w["mode"] == "nav":
            continue    # navigation runs are tests (and the graded runs), never training data
        if w["n"] < 5:
            print(f"skipping {name}: {w['n']} steps")
            continue
        doc = W.write_labels(w)
        if doc.get("exclude"):
            print(f"skipping {name}: excluded ({doc.get('why', 'see its _labels.json')})")
            continue
        out.append({"name": name, "person": w["person"], "mode": w["mode"],
                    "H": w["step_heading"], "y": W.labels(w, doc)})
    return out


def main():
    walk_list = load_all()
    if not walk_list:
        sys.exit(f"no walks in {W.DATA_DIR}: run pull_walks.py and label_walks.py first")
    print(f"{len(walk_list)} walks: " + ", ".join(f"{w['name']} ({len(w['y'])})" for w in walk_list))
    results = []
    if len(walk_list) > 1:
        print("\nleave one walk out (with the board's 2-step hold):")
        for i, w in enumerate(walk_list):
            rng = np.random.default_rng(SEED)
            spec, *_ = fit(*dataset(walk_list[:i] + walk_list[i + 1:], rng))
            r = judge(w, spec)
            results.append(r)
            segs = "  ".join(f"{g['action']}@{g['labelled'][0]}" + (f"->{g['shown_from']}" if g["shown_from"] else "->MISSED")
                             for g in r["segments"])
            print(f"  {w['name']}: {r['step_acc']:.0%} of steps, {r['missed']} missed, "
                  f"{r['false_alarm_steps']} false-alarm steps | {segs}")
        figure(walk_list, results, W.FIG_DIR / "policy_held_out.png")
        print("  figure:", W.FIG_DIR / "policy_held_out.png")

    rng = np.random.default_rng(SEED)
    X, Y = dataset(walk_list, rng)
    spec, net, mean, std, loss = fit(X, Y)
    with torch.no_grad():
        pt = torch.softmax(net(torch.tensor((X[:500] - mean) / std, dtype=torch.float32)), dim=1).numpy()
    diff = float(np.abs(policy_from(spec)(X[:500]) - pt).max())
    spec["summary"] = {"trained": datetime.now().strftime("%Y-%m-%d %H:%M"), "walks": len(walk_list),
                       "people": sorted({w["person"] for w in walk_list}),
                       "modes": {m: sum(w["mode"] == m for w in walk_list) for m in ("demo", "dagger", "nav")},
                       "held_out_step_acc": round(float(np.mean([r["step_acc"] for r in results])), 3) if results else None,
                       "held_out_missed": sum(r["missed"] for r in results) if results else None}
    with open(MODEL_PATH, "w") as f:
        json.dump(spec, f)
    print(f"\nfinal policy on all {len(walk_list)} walks ({len(Y)} steps with augmentation), "
          f"training loss {loss:.3f}; numpy vs PyTorch max diff {diff:.1e}")
    print("wrote", MODEL_PATH)

    history = json.load(open(RESULTS_PATH)) if RESULTS_PATH.exists() else []
    history.append({"trained": spec["summary"]["trained"], "walks": [w["name"] for w in walk_list],
                    "summary": spec["summary"], "held_out": [{k: v for k, v in r.items() if k != "shown"}
                                                             for r in results]})
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(RESULTS_PATH, "w") as f:
        json.dump(history, f, indent=1)
    print("next: python3 tools/deploy.py CampusNavigator/unoq/campus-navigator   (or copy just nav_model.json)")


if __name__ == "__main__":
    main()
