"""Stage-1 gate probe: does a local LLM actually run on this UNO Q?

Deploys the arduino:llm brick (which talks OpenAI-API to the llamacpp-runner
sibling container). We just want proof-of-life + timing, not the real app.
Prints clearly-marked PROBE lines so `arduino-app-cli app logs` is readable.
"""
import time
import traceback

from arduino.app_utils import App
from arduino.app_bricks.llm import LargeLanguageModel

SYS = (
    "You control a small robot. Output ONLY a JSON array of skill-calls.\n"
    'Skills: led_text {"text":"<words>"}; refuse {"reason":"<why>"}.\n'
    'Example: "Write HI" -> [{"skill":"led_text","args":{"text":"HI"}}]'
)

TESTS = [
    "Write HI on the LED matrix",
    "What is the capital of France?",
]


def probe():
    print("PROBE: start", flush=True)
    try:
        t0 = time.time()
        llm = LargeLanguageModel(system_prompt=SYS, temperature=0.0, max_tokens=64)
        print(f"PROBE: brick init {time.time() - t0:.1f}s", flush=True)
        try:
            print(f"PROBE: available models = {llm.list_models()}", flush=True)
        except Exception as e:
            print(f"PROBE: list_models failed: {e}", flush=True)

        for cmd in TESTS:
            t1 = time.time()
            out = llm.chat(cmd)
            print(f"PROBE: [{time.time() - t1:.1f}s] {cmd!r} -> {out!r}", flush=True)
    except Exception as e:
        print(f"PROBE: ERROR {type(e).__name__}: {e}", flush=True)
        traceback.print_exc()
    print("PROBE: done", flush=True)
    raise StopIteration


App.run(user_loop=probe)
