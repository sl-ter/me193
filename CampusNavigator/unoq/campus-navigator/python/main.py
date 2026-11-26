"""UNO Q - Linux side of the campus navigator.

Built on the activity wearable (same shin rig, same sketch, same step net):
it counts steps with the wearable's neural net (shin only: the phone is in
your hand as the screen), tracks heading with the gyro (nav.py), and serves a
phone page on port 7000 to drive it. The same page also works from GitHub
Pages over MQTT, in case the port isn't reachable.

A walk:
  1. Start on the page (mode, who's walking). Stand still at the start spot,
     facing the start direction, until the matrix stops counting down
     (CALIB_S of stillness: the gyro's zero and gravity).
  2. Walk. Every step gets the route features (nav.Route) and, in navigate
     modes, the policy's instruction (nav_model.json, trained by
     CampusNavigator/train_nav.py).
  3. Stop on the page at the destination.

Modes:
  demo    someone who knows the way walks it; "Stairs" taps mark the stairs.
          The instructions are worked out afterwards (label_walks.py).
  nav     the policy guides; nothing is corrected.
  dagger  the policy guides and the expert taps the right instruction when
          it's wrong (DAgger). A correction holds for CORRECT_STEPS steps.

Each walk saves to /app/data/walks (this app's folder on the board):
  <walk>.csv          every 100 Hz sample, from the start of the stand-still
  <walk>_events.jsonl the start, the end of the stand-still ("go"), every
                      step with its features and instruction, every tap, the stop

Another rig: mount.json maps its IMU onto the wearable's axes (AXES_NOTE) as
the samples arrive, so the step net sees what it was trained on and the saved
walks look like the wearable's. "rotation" has one row per wearable axis
(x, y, z) in this IMU's axes; this IMU's offsets and gains are taken off, and the
wearable's own small gyro offset (which the step net learned with) is put
back. No mount.json = the wearable's own rig.

Page / MQTT (topic ME193/Sam/nav):
  GET /state, .../state     the snapshot below, ~3 a second
  POST /cmd, .../cmd        {"cmd": "start", "mode": ..., "person": ..., "time": "20261123-153000"}
                            {"cmd": "stop"} / {"cmd": "stairs"} / {"cmd": "correct", "action": ...}
"""
import json
import os
import queue
import re
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import paho.mqtt.client as mqtt
from arduino.app_utils import App, Bridge, Frame

import nav
import steps as S

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = "/app/data/walks"
PAGE_PATH = os.path.join(HERE, "web", "index.html")
STEPS_PATH = os.path.join(HERE, "steps_model.json")
POLICY_PATH = os.path.join(HERE, "nav_model.json")
MOUNT_PATH = os.path.join(HERE, "mount.json")
WEB_PORT = 7000
BROKER = "broker.emqx.io"   # as in the wearable: test.mosquitto.org is unreachable from Tufts
TOPIC = "ME193/Sam/nav"

RATE_HZ = 100
ACC_LSB_PER_G = 2048.0      # +-16 g
GYRO_LSB_PER_DPS = 16.4     # +-2000 deg/s
MAX_BATCH = 7               # must match the sketch
STATE_EVERY = 0.3
MQTT_EVERY = 0.5
STILL_GYRO_DPS = 15         # the stand-still starts over if the shin turns faster than this...
STILL_ACC_G = 0.1           # ...or |a| is this far from 1 g
HOLD_STEPS = 2              # a new instruction must win 2 steps in a row before it's shown
CORRECT_STEPS = 4           # a correction holds for this step and the next 3
MAX_WALK_S = 15 * 60
HEADING_KEEP = 5 * RATE_HZ  # samples of heading history (a step's heading is read nav.LAG after it)
MODES = ("demo", "nav", "dagger")
COLUMNS = "seq,t_s,ax_g,ay_g,az_g,gx_dps,gy_dps,gz_dps"
AXES_NOTE = "+Y up the shin (toward the knee), +Z forward out of the shin, +X to the wearer's left"

commands = queue.Queue()
snapshot = {"state": "starting"}     # what the page sees; replaced whole, so reading it needs no lock

try:
    with open(MOUNT_PATH) as f:
        MOUNT = json.load(f)
except FileNotFoundError:
    MOUNT = None
ROT = np.array(MOUNT["rotation"], float) if MOUNT else np.eye(3)
ACC_OFF = np.array(MOUNT["acc_offset_g"], float) if MOUNT else np.zeros(3)
ACC_GAIN = np.array(MOUNT["acc_gain"], float) if MOUNT else np.ones(3)
GYRO_OFF = np.array(MOUNT["gyro_offset_dps"], float) if MOUNT else np.zeros(3)
TRAIN_GYRO_OFF = np.array(MOUNT["wearable_gyro_offset_dps"], float) if MOUNT else np.zeros(3)


# ---- Web page (port 7000) ---------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, kind):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(PAGE_PATH, "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
        elif self.path.startswith("/state"):
            self._send(200, json.dumps(snapshot).encode(), "application/json")
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self):
        if not self.path.startswith("/cmd"):
            self._send(404, b"not found", "text/plain")
            return
        try:
            cmd = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            self._send(400, b"not JSON", "text/plain")
            return
        commands.put(cmd)
        self._send(200, json.dumps({"ok": True}).encode(), "application/json")

    def log_message(self, *args):
        pass


def start_web():
    try:
        server = ThreadingHTTPServer(("0.0.0.0", WEB_PORT), Handler)
    except OSError as e:
        print(f"web page: can't listen on {WEB_PORT}: {e}", flush=True)
        return
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"web page on port {WEB_PORT}", flush=True)


# ---- MQTT (the fallback for the page) ---------------------------------------
def on_connect(client, userdata, flags, reason_code, properties):
    client.subscribe(TOPIC + "/cmd", qos=1)
    print(f"MQTT connected ({reason_code})", flush=True)


def on_message(client, userdata, msg):
    try:
        commands.put(json.loads(msg.payload))
    except ValueError:
        pass


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"nav-board-{int(time.time())}")
client.on_connect = on_connect
client.on_message = on_message
client.reconnect_delay_set(min_delay=1, max_delay=10)
client.connect_async(BROKER, 1883, keepalive=15)   # retries in the background; the walk never waits on it
client.loop_start()


# ---- LED matrix -------------------------------------------------------------
GLYPHS = {   # 5 wide x 7 tall
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "?": ["01110", "10001", "00001", "00010", "00100", "00000", "00100"],
}
PICTURES = {   # 13 x 8
    "straight": ["0000001000000", "0000011100000", "0000111110000", "0001101011000",
                 "0000001000000", "0000001000000", "0000001000000", "0000001000000"],
    "left":     ["0000000000000", "0001000000000", "0011000000000", "0111111111110",
                 "0111111111110", "0011000000000", "0001000000000", "0000000000000"],
    "right":    ["0000000000000", "0000000001000", "0000000001100", "0111111111110",
                 "0111111111110", "0000000001100", "0000000001000", "0000000000000"],
    "stairs":   ["1110000000000", "0010000000000", "0011100000000", "0000100000000",
                 "0000111000000", "0000001000000", "0000001110000", "0000000011111"],
    "arrived":  ["0000000000000", "0000000000011", "0000000000110", "0000000001100",
                 "1100000011000", "0110000110000", "0011001100000", "0001111000000"],
    "uturn":    ["0000000000000", "0001111110000", "0010000001000", "0010000001000",
                 "1111100001000", "0111000001000", "0010000001000", "0000000001000"],
}
BRIGHT = 7


def text_frame(text):
    arr = np.zeros((8, 13), dtype=np.uint8)
    x0 = (13 - (len(text) * 6 - 1)) // 2
    for i, ch in enumerate(text):
        for y, row in enumerate(GLYPHS.get(ch, GLYPHS["?"])):
            for dx, bit in enumerate(row):
                if bit == "1":
                    arr[y, x0 + i * 6 + dx] = BRIGHT
    return arr


def rows_frame(rows):
    return np.array([[BRIGHT if c == "1" else 0 for c in row] for row in rows], dtype=np.uint8)


last_frame = None


def show(arr):
    global last_frame
    data = Frame(arr).to_board_bytes()
    if data == last_frame:
        return
    try:
        Bridge.call("draw", data)
        last_frame = data
    except Exception as e:
        print("matrix draw failed:", e, flush=True)


# ---- Walks ------------------------------------------------------------------
def safe_name(text):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", str(text))[:80]


class Walk:
    def __init__(self, cmd, policy):
        self.mode = cmd.get("mode") if cmd.get("mode") in MODES else "demo"
        self.person = safe_name(cmd.get("person") or "unknown").upper()
        stamp = safe_name(cmd.get("time") or f"board{int(time.time())}")
        self.name = f"{self.person}_{self.mode}_{stamp}"
        self.policy = policy if self.mode != "demo" else None
        self.state = "calib"
        self.t_start = time.time()
        self.still = []                  # (seq, v) of the stand-still so far
        self.go_seq = None
        self.heading = None
        self.hist = deque(maxlen=HEADING_KEEP)   # (seq, heading)
        self.route = nav.Route()
        self.deg = 0.0
        self.shown = self.pending = None
        self.pending_n = 0
        self.raw = None
        self.probs = None
        self.correct_action, self.correct_left = None, 0
        self.stairs = False
        self.taps = 0
        self.last_seq = None
        os.makedirs(DATA_DIR, exist_ok=True)
        self.path = os.path.join(DATA_DIR, self.name + ".csv")
        self.csv = open(self.path, "w")
        self.csv.write(f"# person={self.person} mode={self.mode} rate_hz={RATE_HZ} accel_range_g=16 "
                       f"gyro_range_dps=2000 time={stamp}\n# axes: {AXES_NOTE}\n{COLUMNS}\n")
        self.events = open(self.path[:-4] + "_events.jsonl", "w")
        self.first_seq = None
        self.log({"type": "start", "mode": self.mode, "person": self.person, "time": stamp,
                  "policy": policy.spec.get("summary") if self.policy else None,
                  "calib_s": nav.CALIB_S, "lag": nav.LAG, "hold_steps": HOLD_STEPS,
                  "correct_steps": CORRECT_STEPS, "mount": MOUNT})

    def log(self, event):
        self.events.write(json.dumps(event) + "\n")
        self.events.flush()

    def add(self, seq, v):
        if self.first_seq is None:
            self.first_seq = seq
        self.last_seq = seq
        self.csv.write(f"{seq},{(seq - self.first_seq) / RATE_HZ:.2f},{v[0]:.4f},{v[1]:.4f},{v[2]:.4f},"
                       f"{v[3]:.2f},{v[4]:.2f},{v[5]:.2f}\n")
        if self.state == "calib":
            moving = (np.linalg.norm(v[3:]) > STILL_GYRO_DPS
                      or abs(np.linalg.norm(v[:3]) - 1.0) > STILL_ACC_G)
            self.still = [] if moving else self.still + [(seq, v)]
            if len(self.still) >= nav.CALIB_S * RATE_HZ:
                self.heading = nav.Heading(np.array([x for _, x in self.still]))
                self.go_seq = seq + 1
                self.state = "walking"
                self.log({"type": "go", "seq": self.go_seq, "calib_from": self.still[0][0]})
                print(f"{self.name}: go at seq {self.go_seq}", flush=True)
        else:
            self.deg = self.heading.update(v)
            self.hist.append((seq, self.deg))

    def heading_at(self, seq):
        for s, d in reversed(self.hist):
            if s <= seq:
                return d
        return self.hist[0][1] if self.hist else 0.0

    def on_step(self, seq):
        deg = self.heading_at(seq + nav.LAG)
        f = self.route.step(deg)
        event = {"type": "step", "seq": seq, "n": self.route.n, "heading": round(deg, 2),
                 "f": [round(x, 3) for x in f]}
        if self.policy:
            self.probs = self.policy(f)
            self.raw = nav.ACTIONS[int(np.argmax(self.probs))]
            if self.shown is None or self.raw == self.shown:
                self.shown, self.pending, self.pending_n = self.raw, None, 0
            elif self.raw == self.pending:
                self.pending_n += 1
                if self.pending_n >= HOLD_STEPS:
                    self.shown, self.pending, self.pending_n = self.raw, None, 0
            else:
                self.pending, self.pending_n = self.raw, 1
            event.update(p=[round(float(x), 3) for x in self.probs], policy=self.raw, shown=self.shown)
            if self.correct_left > 0:
                event["corrected"] = self.correct_action
                self.correct_left -= 1
        if self.mode == "demo":
            event["stairs"] = self.stairs
        self.log(event)

    def instruction(self):
        """What the page and the matrix show right now."""
        if self.correct_left > 0:
            return self.correct_action
        return self.shown

    def tap_stairs(self):
        self.stairs = not self.stairs
        self.taps += 1
        self.log({"type": "tap", "what": "stairs_on" if self.stairs else "stairs_off",
                  "seq": self.last_seq, "n": self.route.n})

    def correct(self, action):
        if self.mode != "dagger" or action not in nav.ACTIONS:
            return
        self.correct_action, self.correct_left = action, CORRECT_STEPS
        self.taps += 1
        # The current step (already logged) is corrected too: label_walks.py
        # applies a correction from step n onward.
        self.log({"type": "correct", "action": action, "seq": self.last_seq, "n": self.route.n})

    def finish(self, why="stopped"):
        self.log({"type": "stop", "why": why, "seq": self.last_seq, "n": self.route.n})
        self.csv.close()
        self.events.close()
        result = {"walk": self.name, "steps": self.route.n, "turns": self.route.turns,
                  "heading": round(self.deg), "seconds": round(time.time() - self.t_start), "why": why}
        print("saved " + json.dumps(result), flush=True)
        return result

    def status(self, now):
        s = {"walk": self.name, "mode": self.mode, "phase": self.state,
             "elapsed_s": round(now - self.t_start), "steps": self.route.n,
             "heading": round(self.deg), "turns": self.route.turns, "since_turn": self.route.since,
             "stairs": self.stairs, "instruction": self.instruction(), "policy": self.raw,
             "correcting": self.correct_left, "taps": self.taps}
        if self.state == "calib":
            s["still_left_s"] = round(nav.CALIB_S - len(self.still) / RATE_HZ, 1)
        if self.probs is not None:
            s["probs"] = {a: round(float(p), 2) for a, p in zip(nav.ACTIONS, self.probs)}
        return s


# ---- Main loop --------------------------------------------------------------
walk = None
last_result = None
imu_state = "?"
drops = errors = 0
recent = deque()                 # arrival times of recent samples, for the measured rate
last_state = last_mqtt = last_imu_check = 0.0
saved_until = 0.0
started = False
counter = S.StepCounter(STEPS_PATH)


policy_cache = (None, None)      # (file time, Policy)


def load_policy():
    """nav_model.json, re-read only when it changes (so a new one copied up
    with deploy.py --cmd is used from the next walk, without a restart)."""
    global policy_cache
    if not os.path.exists(POLICY_PATH):
        return None
    mtime = os.path.getmtime(POLICY_PATH)
    if policy_cache[0] != mtime:
        try:
            policy_cache = (mtime, nav.Policy(POLICY_PATH))
        except Exception as e:
            print("nav_model.json didn't load:", e, flush=True)
            policy_cache = (mtime, None)
    return policy_cache[1]


def drain():
    """Pull every waiting sample from the sketch: [(seq, (ax, ay, az, gx, gy, gz)), ...]."""
    global drops, errors
    out = []
    for _ in range(40):        # 40 x 7 samples is far more than ever piles up
        first, drops, errors, hexdata = Bridge.call("imu_batch").split(",")
        drops, errors, first = int(drops), int(errors), int(first)
        n = len(hexdata) // 24
        if n:
            raw = np.frombuffer(bytes.fromhex(hexdata), dtype=">i2").reshape(n, 6).astype(float)
            raw[:, :3] /= ACC_LSB_PER_G
            raw[:, 3:] /= GYRO_LSB_PER_DPS
            raw[:, :3] = ((raw[:, :3] - ACC_OFF) / ACC_GAIN) @ ROT.T
            raw[:, 3:] = (raw[:, 3:] - GYRO_OFF) @ ROT.T + TRAIN_GYRO_OFF
            out.extend((first + i, tuple(raw[i])) for i in range(n))
        if n < MAX_BATCH:
            break
    return out


def handle_command(cmd):
    global walk, last_result, saved_until
    kind = cmd.get("cmd")
    if kind == "start" and walk is None:
        policy = load_policy()
        if cmd.get("mode") in ("nav", "dagger") and policy is None:
            last_result = {"error": "no nav_model.json on the board yet: train first, or use demo mode"}
            return
        walk = Walk(cmd, policy)
        last_result = None
        print(f"walk {walk.name} started", flush=True)
    elif kind == "stop" and walk is not None:
        last_result = walk.finish()
        walk = None
        saved_until = time.time() + 3
    elif kind == "stairs" and walk is not None:
        walk.tap_stairs()
    elif kind == "correct" and walk is not None:
        walk.correct(cmd.get("action"))


def update_snapshot(now):
    global snapshot
    while recent and now - recent[0] > 2.0:
        recent.popleft()
    saved = (len([f for f in os.listdir(DATA_DIR) if f.endswith("_events.jsonl")])
             if os.path.isdir(DATA_DIR) else 0)
    policy = load_policy() if walk is None else walk.policy
    snapshot = {"t": now, "state": "walk" if walk else "idle", "imu": imu_state,
                "rate_hz": round(len(recent) / 2.0, 1), "drops": drops, "errors": errors,
                "walks_on_board": saved, "model": policy.spec.get("summary") if policy else None,
                "walk": walk.status(now) if walk else None, "last": last_result}


def update_matrix(now):
    if walk is None:
        if now < saved_until:
            show(rows_frame(PICTURES["arrived"]))
        elif imu_state == "not found":
            show(text_frame("E!"))
        else:
            show(text_frame("OK"))
    elif walk.state == "calib":
        show(text_frame(str(int(nav.CALIB_S - len(walk.still) / RATE_HZ) + 1)))
    elif walk.instruction():
        show(rows_frame(PICTURES[walk.instruction()]))
    else:
        show(text_frame(f"{walk.route.n % 100:02d}"))


def loop():
    global walk, imu_state, last_state, last_mqtt, last_imu_check, started, last_result, saved_until
    now = time.time()
    try:
        if not started or now - last_imu_check > 5:
            imu_state = Bridge.call("imu_status")
            last_imu_check = now
            if not started:
                print("IMU:", imu_state, flush=True)
                print("step net:", counter.spec.get("summary"), flush=True)
                print("mount:", MOUNT["rig"] if MOUNT else "the wearable's own (no mount.json)", flush=True)
                print("policy:", "loaded" if load_policy() else "nav_model.json missing (demo mode only)", flush=True)
                start_web()
                started = True
        samples = drain()
    except Exception as e:
        print("Bridge error:", e, flush=True)
        time.sleep(0.5)
        return

    recent.extend([now] * len(samples))
    for seq, v in samples:
        counter.add_shin(seq, v)
        if walk is not None:
            walk.add(seq, v)
    if samples:
        try:
            new = counter.update(samples[-1][0])
        except Exception as e:
            print("step net failed:", e, flush=True)
            new = []
        if walk is not None and walk.go_seq is not None:
            for s in new:
                if s >= walk.go_seq:
                    walk.on_step(s)

    while not commands.empty():
        handle_command(commands.get())

    if walk is not None and now - walk.t_start > MAX_WALK_S:
        last_result = walk.finish("too long")
        walk = None
        saved_until = now + 3

    if now - last_state >= STATE_EVERY:
        update_snapshot(now)
        last_state = now
    if now - last_mqtt >= MQTT_EVERY and client.is_connected():
        client.publish(TOPIC + "/state", json.dumps(snapshot))
        last_mqtt = now
    update_matrix(now)
    time.sleep(0.02)


App.run(user_loop=loop)
