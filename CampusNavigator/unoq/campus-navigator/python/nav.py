"""Campus navigator: where you are along the route, and what to do next.

Shared like the wearable's steps.py: CampusNavigator/train_nav.py builds its
training data with these functions, and the board's main.py runs them live,
so both sides compute the same numbers. numpy only (the board has no PyTorch).

No GPS, no Wi-Fi positioning, no compass (the MPU-6050 has no magnetometer).
Everything is relative to the start: every walk starts at the same spot,
facing the same way, standing still for CALIB_S so the gyro's zero and the
direction of gravity can be measured.

- Heading: the gyro's rotation about gravity, integrated. + = turned left.
- Steps: from the wearable's step net (steps.py), shin only.
- Route: per step, how far along the route you are (steps, heading,
  dead-reckoned x/y in strides, steps since the last turn, turns so far).
- Policy: a small MLP (trained in PyTorch by train_nav.py, exported to
  nav_model.json) that turns those numbers into an instruction.
"""
import json
import math

import numpy as np

RATE_HZ = 100
ACTIONS = ["straight", "left", "right", "stairs", "arrived", "uturn"]   # uturn: turn around, to the left
CALIB_S = 2.0            # stand still this long at the start
TILT_GAIN = 0.02         # per sample: how hard the accelerometer pulls the gravity estimate
TILT_TOL_G = 0.15        # ...but only while |a| is within this of 1 g (foot flat on the ground)
TURN_DEG = 50            # a settled heading this far from the last one is a turn
SETTLE_STEPS = 1         # heading is settled when it moved < SETTLE_DEG over the last SETTLE_STEPS steps
SETTLE_DEG = 20          # (1 and 20 found the most turnarounds in the wearable's walk_turns data without extras)
LAG = 100                # a step's heading is read 1 s after it (the step net reports steps ~1.3 s late, so it's in)
FEATURES = ["steps", "heading", "x", "y", "since_turn", "turns"]


class Heading:
    """Heading from the shin's gyro. The gravity direction (in the sensor's
    axes) is carried along by the gyro and nudged toward the accelerometer
    whenever the shin isn't accelerating; the heading rate is the gyro's
    component along it. Shin swing is about a horizontal axis, so it mostly
    doesn't count; turning your body is about gravity, so it does."""

    def __init__(self, still):
        """still: (n, 6) samples of standing still (ax, ay, az g; gx, gy, gz deg/s)."""
        still = np.asarray(still, dtype=float)
        self.bias = np.median(still[:, 3:], axis=0)
        g = still[:, :3].mean(axis=0)
        self.g = g / np.linalg.norm(g)
        self.deg = 0.0

    def update(self, v):
        a, w = np.asarray(v[:3], dtype=float), np.asarray(v[3:], dtype=float) - self.bias
        self.g = self.g - np.cross(np.radians(w), self.g) / RATE_HZ
        an = np.linalg.norm(a)
        if abs(an - 1.0) < TILT_TOL_G:
            self.g = self.g + TILT_GAIN * (a / an - self.g)
        self.g /= np.linalg.norm(self.g)
        self.deg += float(w @ self.g) / RATE_HZ
        return self.deg


def headings(imu, calib_n):
    """Heading at every sample of a recording whose first calib_n samples are
    the stand-still. (n, 6) -> (n,), 0 for the stand-still."""
    imu = np.asarray(imu, dtype=float)
    h = Heading(imu[:calib_n])
    out = np.zeros(len(imu))
    for i in range(calib_n, len(imu)):
        out[i] = h.update(imu[i])
    return out


class Route:
    """How far along the route you are, updated at every step."""

    def __init__(self):
        self.n = 0
        self.x = self.y = 0.0
        self.ref = 0.0           # the heading of the current straight stretch
        self.since = 0
        self.turns = 0
        self.recent = []         # the last few steps' headings

    def step(self, deg):
        """One step, walked at heading deg. Returns this step's features."""
        self.n += 1
        self.since += 1
        self.x += math.cos(math.radians(deg))
        self.y += math.sin(math.radians(deg))
        self.recent = (self.recent + [deg])[-(SETTLE_STEPS + 1):]
        if len(self.recent) > SETTLE_STEPS and max(self.recent) - min(self.recent) < SETTLE_DEG:
            if abs(deg - self.ref) > TURN_DEG:
                self.turns += 1
                self.since = 0
            self.ref = deg       # settled: follow slow drift and gentle curves too
        return self.features(deg)

    def features(self, deg):
        return [self.n, deg, self.x, self.y, self.since, self.turns]


def step_features(heading, step_seqs):
    """Features at each step of a recording: heading is per sample (from
    headings()), step_seqs the steps' sample indices. Matches what the board
    computes live."""
    r = Route()
    return np.array([r.step(heading[min(s + LAG, len(heading) - 1)]) for s in step_seqs], dtype=float)


class Policy:
    """The exported MLP: normalise, Linear-ReLU-...-Linear, softmax."""

    def __init__(self, path):
        with open(path) as f:
            self.spec = json.load(f)
        self.mean = np.array(self.spec["mean"])
        self.std = np.array(self.spec["std"])
        self.layers = [(np.array(l["w"]), np.array(l["b"])) for l in self.spec["layers"]]

    def __call__(self, features):
        """(n, 6) or (6,) -> probabilities over ACTIONS."""
        h = (np.asarray(features, dtype=float) - self.mean) / self.std
        for i, (w, b) in enumerate(self.layers):
            h = h @ w.T + b
            if i < len(self.layers) - 1:
                h = np.maximum(h, 0.0)
        e = np.exp(h - h.max(axis=-1, keepdims=True))
        return e / e.sum(axis=-1, keepdims=True)
