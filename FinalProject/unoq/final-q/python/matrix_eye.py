"""
matrix_eye.py -- an animated eyeball for the UNO Q's 8x13 LED matrix.

The Q's "face", and a built-in warm/cold cue:
  - model still warming  -> a dim 'sleeping' line that pulses (NOT ready -- don't fire)
  - warm + idle          -> an eye that looks around and blinks (ready)
  - handling a command   -> the pupil becomes a small spinning loader

Shape/brightness/timing were tuned in the "UNO Q Eye Lab" simulator (Sam, 2026-12-07)
and the constants below are those exact values. Frames are numpy uint8 (8,13),
brightness 0-7 -- the same format matrix_text uses, straight to draw().
"""

import math

import numpy as np

ROWS, COLS = 8, 13
CX, CY = (COLS - 1) / 2.0, (ROWS - 1) / 2.0

# --- tuned in the Eye Lab (do not hand-edit without re-checking in the sim) ---
RX, RY, SHAPE = 6.5, 3.9, 1.6          # eye half-width / half-height / roundness (<2 = almond)
PUPIL_R, GAZE_AMT = 2.1, 3.0           # round pupil radius / how far it looks left-right
SCLERA, RIM, PUPIL = 1, 4, 7           # brightness 0-7: eye-white / outline / pupil
RIM_T = 0.70                           # ellipse d >= RIM_T -> outline, else eye-white fill
LASH_N, LASH_LEN = 3, 1                # eyelash dots per side / length (rows)
SPIN_N, SPIN_DOT = 3, 0.9              # spinner: dot count / dot radius
SPIN_RX, SPIN_RY = 1.5, 2.1            # spinner orbit radii
SPIN_SPD = 1.5                         # spinner speed (rev/s = SPIN_SPD/2)
SPIN_EYE = True                        # faint eye outline behind the spinner
BLINK_S = 4.5                          # average seconds between blinks (used by the loop)


def _blank():
    return np.zeros((ROWS, COLS), dtype=np.uint8)


def _lashes(f):
    if LASH_N <= 0:
        return
    top = max(0, int(round(CY - RY)) - 1)
    bot = min(ROWS - 1, int(round(CY + RY)) + 1)
    for i in range(LASH_N):
        x = int(round(CX + (i - (LASH_N - 1) / 2.0) * 2.4))
        if not (0 <= x < COLS):
            continue
        for L in range(LASH_LEN):
            if top - L >= 0:
                f[top - L, x] = RIM
            if bot + L < ROWS:
                f[bot + L, x] = RIM


def eye_frame(gaze=0.0, open_frac=1.0):
    """gaze: -1 (full left) .. +1 (full right). open_frac: 1 open .. 0 closed (blink)."""
    if open_frac < 0.3:                        # closed: a lid line
        f = _blank()
        f[int(round(CY)), 2:COLS - 2] = RIM
        return f
    f = _blank()
    ry = max(0.7, RY * open_frac)
    for y in range(ROWS):
        for x in range(COLS):
            d = abs((x - CX) / RX) ** SHAPE + abs((y - CY) / ry) ** SHAPE
            if d <= 1.0:
                f[y, x] = RIM if d >= RIM_T else SCLERA
    px, py = CX + gaze * GAZE_AMT, CY          # round pupil, slides with gaze
    for y in range(ROWS):
        for x in range(COLS):
            d = abs((x - CX) / RX) ** SHAPE + abs((y - CY) / ry) ** SHAPE
            if d <= 1.0 and math.hypot(x - px, y - py) <= PUPIL_R:
                f[y, x] = PUPIL
    if open_frac > 0.6:
        _lashes(f)
    return f


def thinking_frame(angle):
    """SPIN_N dots orbiting in a tight circle over a faint eye outline. `angle` in radians."""
    f = _blank()
    if SPIN_EYE:
        for y in range(ROWS):
            for x in range(COLS):
                d = abs((x - CX) / RX) ** SHAPE + abs((y - CY) / RY) ** SHAPE
                if RIM_T <= d <= 1.0:
                    f[y, x] = max(1, RIM - 1)
    for k in range(SPIN_N):
        a = angle + k * (2 * math.pi / SPIN_N)
        dx, dy = CX + SPIN_RX * math.cos(a), CY + SPIN_RY * math.sin(a)
        for y in range(ROWS):
            for x in range(COLS):
                if math.hypot(x - dx, y - dy) <= SPIN_DOT:
                    f[y, x] = PUPIL
    return f


def warming_frame(phase):
    """Dim 'sleeping' line that slowly pulses while the model is still cold."""
    f = _blank()
    b = 1 + (phase % 3)
    f[int(round(CY)), 2:COLS - 2] = b
    return f
