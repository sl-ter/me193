#!/usr/bin/env python3
"""
commander.py -- laptop-side test client for final-q.

Publishes commands to ME193/q/<name>/cmd and prints whatever the board sends
back on ME193/q/<name>/status. Use it to exercise the board without the LLM
(stage 0) and later to send plain English (stage 1+).

Examples:
    python commander.py led_text "HI"
    python commander.py say ME193/sam "I am done"
    python commander.py status
    python commander.py demo                 # the brief's canonical sequence
    python commander.py raw '[{"skill":"led_text","args":{"text":"HI"}}]'
    python commander.py nl "write HI then tell me you are done"   # stage 1+

Env: Q_NAME (default sam), Q_BROKER (default broker.emqx.io), Q_PORT (1883).
Note: the Q, web console and C2 map all run on broker.emqx.io now (test.mosquitto.org
kept silently dropping the Q's connection), so this defaults there too — otherwise a
command publishes to a broker the Q isn't on and you get silence. Override with Q_BROKER
(e.g. the brief's test.mosquitto.org) if you point the Q elsewhere.
"""

import hashlib
import hmac
import json
import os
import sys
import time

import paho.mqtt.client as mqtt

NAME = os.environ.get("Q_NAME", "sam")
BROKER = os.environ.get("Q_BROKER", "broker.emqx.io")
PORT = int(os.environ.get("Q_PORT", "1883"))
CMD_TOPIC = f"ME193/q/{NAME}/cmd"
STATUS_TOPIC = f"ME193/q/{NAME}/status"
LISTEN_S = float(os.environ.get("LISTEN_S", "25"))  # LLM replies can take 10-20s


def build_payload(argv):
    verb = argv[0]
    if verb == "led_text":
        return json.dumps({"skill": "led_text", "args": {"text": argv[1]}})
    if verb == "say":
        return json.dumps({"skill": "mqtt_say", "args": {"topic": argv[1], "message": argv[2]}})
    if verb == "status":
        return json.dumps({"skill": "status", "args": {}})
    if verb == "demo":
        return json.dumps([
            {"skill": "led_text", "args": {"text": "HI"}},
            {"skill": "mqtt_say", "args": {"topic": f"ME193/{NAME}", "message": "I am done"}},
        ])
    if verb == "raw":
        return argv[1]
    if verb == "nl":          # plain English -- only works once the LLM is in (stage 1+)
        return argv[1]
    raise SystemExit(f"unknown verb {verb!r}; see the docstring")


def sign(payload):
    """Wrap a command in a signed envelope the board's guard will accept.
    Enabled by Q_SIGN=1 + Q_CMD_KEY=<secret>. Without Q_SIGN we publish the bare
    command -- which is exactly what a 'forged' command looks like to the guard."""
    key = os.environ.get("Q_CMD_KEY", "")
    nonce = os.urandom(8).hex()
    ts = int(time.time())
    sig = hmac.new(key.encode(), f"{payload}|{nonce}|{ts}".encode(),
                   hashlib.sha256).hexdigest()
    return json.dumps({"cmd": payload, "nonce": nonce, "ts": ts, "sig": sig})


def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode())
    except ValueError:
        data = msg.payload.decode()
    print(f"  <- {msg.topic}: {data}")


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    payload = build_payload(sys.argv[1:])
    if os.environ.get("Q_SIGN", "0") == "1" and os.environ.get("Q_CMD_KEY"):
        payload = sign(payload)

    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1)
    except AttributeError:
        client = mqtt.Client()
    client.on_message = on_message
    client.connect(BROKER, PORT, keepalive=60)
    client.subscribe(STATUS_TOPIC)
    client.loop_start()
    time.sleep(0.5)

    print(f"-> {CMD_TOPIC}: {payload}")
    client.publish(CMD_TOPIC, payload)

    print(f"listening on {STATUS_TOPIC} for {LISTEN_S:.0f}s ...")
    time.sleep(LISTEN_S)
    client.loop_stop()


if __name__ == "__main__":
    main()
