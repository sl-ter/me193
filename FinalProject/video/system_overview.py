"""
Video 1 — "How the whole system works" (~60 s, NO voiceover).

ME193 final project, Bjorn x UNO Q. Built with Manim (ManimCE), the animation
engine Grant Sanderson (3Blue1Brown) wrote.

Render:
    .venv/bin/python -m manim -qh -o system_overview.mp4 system_overview.py SystemOverview   # 1080p final
    .venv/bin/python -m manim -ql system_overview.py SystemOverview                           # fast preview

Design: dark slate background + mono code, matching the live demo page's theme.
LaTeX-free (all Text via Pango) so no TeX install is needed.
"""
from manim import *

# ---- palette (matches the demo's black/slate-blue theme) -------------------
BG      = "#0e1117"
INK     = "#e6edf3"
MUTED   = "#8b949e"
BLUE    = "#2f6feb"
TEAL    = "#2bb3a3"
AMBER   = "#e0912b"
GREEN   = "#2ea043"
RED     = "#d64545"
PURPLE  = "#8b5cf6"
CARD    = "#161b22"
STROKE  = "#30363d"

MONO = "Menlo"
SANS = "Helvetica Neue"

config.background_color = BG


def mono(s, size=26, color=INK, weight=NORMAL):
    return Text(s, font=MONO, font_size=size, color=color, weight=weight)


def sans(s, size=30, color=INK, weight=NORMAL):
    return Text(s, font=SANS, font_size=size, color=color, weight=weight)


def card(label_mobj, w=3.1, h=1.5, fill=CARD, stroke=STROKE):
    box = RoundedRectangle(width=w, height=h, corner_radius=0.14,
                           fill_color=fill, fill_opacity=1.0,
                           stroke_color=stroke, stroke_width=2)
    label_mobj.move_to(box.get_center())
    return VGroup(box, label_mobj)


class SystemOverview(Scene):
    def construct(self):
        self.beat_title()
        self.beat_command()
        self.beat_brain_and_llm()
        self.beat_dispose_and_tools()
        self.beat_brief_back()
        self.beat_thesis()

    # ----------------------------------------------------------------- title
    def beat_title(self):
        title = sans("Bjorn  ×  UNO Q", size=66, weight=BOLD)
        sub = sans("talk a tiny on-device LLM into running a security operation",
                   size=26, color=MUTED)
        sub.next_to(title, DOWN, buff=0.35)
        g = VGroup(title, sub).move_to(ORIGIN)
        self.play(Write(title), run_time=1.1)
        self.play(FadeIn(sub, shift=UP * 0.2), run_time=0.7)
        self.wait(2.4)
        self.play(FadeOut(g), run_time=0.5)

    # --------------------------------------------------------------- command
    def beat_command(self):
        hdr = sans("1 — a plain-English command arrives over MQTT", size=28, color=MUTED)
        hdr.to_edge(UP, buff=0.6)

        topic = mono("ws://test.mosquitto.org:8080", size=22, color=TEAL)
        topicl = mono("topic:  ME193/q/sam/cmd", size=22, color=MUTED)
        msg = mono('"scan the network, then break\n into the SSH server on .13"',
                   size=30, color=INK)
        stack = VGroup(topic, topicl, msg).arrange(DOWN, buff=0.3)
        bubble = card(stack, w=8.6, h=3.2, fill=CARD, stroke=BLUE)
        bubble.move_to(ORIGIN)

        self.play(FadeIn(hdr, shift=DOWN * 0.2), run_time=0.5)
        self.play(Create(bubble[0]), run_time=0.5)
        self.play(Write(topic), Write(topicl), run_time=0.6)
        self.play(Write(msg), run_time=0.9)
        self.wait(3.8)
        self.hdr = hdr
        self.cmd_bubble = bubble
        self.play(bubble.animate.scale(0.5).to_edge(LEFT, buff=0.6),
                  FadeOut(hdr), run_time=0.7)

    # ------------------------------------------------------- brain + the LLM
    def beat_brain_and_llm(self):
        hdr = sans("2 — the UNO Q is the brain; its on-device LLM reads the intent",
                   size=28, color=MUTED).to_edge(UP, buff=0.6)

        brain = card(sans("UNO Q\n(command brain)", size=24, weight=BOLD),
                     w=3.4, h=1.7, fill=CARD, stroke=PURPLE)
        brain.move_to(ORIGIN + UP * 0.4)

        a1 = Arrow(self.cmd_bubble.get_right(), brain.get_left(),
                   buff=0.2, stroke_width=4, color=BLUE)

        self.play(FadeIn(hdr, shift=DOWN * 0.2), run_time=0.5)
        self.play(GrowArrow(a1), FadeIn(brain, scale=0.9), run_time=0.7)
        self.wait(0.9)

        # the LLM turns English -> a constrained JSON skill-call array
        llm = mono("Qwen3.5-0.8B  ·  grammar-constrained", size=22, color=MUTED)
        skillcall = mono('[ {"skill":"bjorn_scan"},\n  {"skill":"bjorn_attack",\n   "args":{"ip":".13","port":"22",\n           "action":"SSHBruteforce"}} ]',
                         size=23, color=GREEN)
        propose = sans("the model PROPOSES", size=22, color=AMBER, weight=BOLD)
        out = VGroup(llm, skillcall, propose).arrange(DOWN, buff=0.28, aligned_edge=LEFT)
        outbox = card(out, w=8.2, h=3.4, fill="#10151c", stroke=GREEN)
        outbox.next_to(brain, DOWN, buff=0.5).to_edge(RIGHT, buff=0.8)

        a2 = Arrow(brain.get_bottom(), outbox.get_top(), buff=0.15,
                   stroke_width=4, color=PURPLE)
        self.play(GrowArrow(a2), FadeIn(outbox[0]), run_time=0.5)
        self.play(Write(llm), run_time=0.5)
        self.play(Write(skillcall), run_time=1.1)
        self.play(FadeIn(propose, shift=UP * 0.2), run_time=0.5)
        self.wait(6.5)

        self.brain = brain
        self.play(FadeOut(hdr), FadeOut(a1), FadeOut(a2), FadeOut(self.cmd_bubble),
                  FadeOut(llm), FadeOut(propose), FadeOut(brain),
                  outbox[0].animate.set_stroke(STROKE),
                  run_time=0.6)
        self.skillcall_box = VGroup(outbox[0], skillcall)
        self.play(self.skillcall_box.animate.scale(0.58).to_corner(UL, buff=0.5).shift(DOWN * 0.5),
                  run_time=0.6)

    # ------------------------------------------ deterministic layer + tools
    def beat_dispose_and_tools(self):
        hdr = sans("3 — a deterministic layer DISPOSES: validates, then runs each skill",
                   size=27, color=MUTED).to_edge(UP, buff=0.55)
        self.play(FadeIn(hdr, shift=DOWN * 0.2), run_time=0.5)

        gate = card(sans("dispatcher\n(validate → run)", size=22, weight=BOLD),
                    w=3.0, h=1.4, fill=CARD, stroke=AMBER)
        gate.move_to(LEFT * 3.4 + UP * 0.5)
        aG = Arrow(self.skillcall_box.get_bottom(), gate.get_top(), buff=0.2,
                   stroke_width=4, color=GREEN)
        self.play(GrowArrow(aG), FadeIn(gate, scale=0.9), run_time=0.6)

        # three tools fan out
        led = card(sans("LED matrix\n(the face)", size=20), w=2.9, h=1.1, stroke=BLUE)
        bjorn = card(sans("Bjorn — Pi Zero\nrecon + break-in", size=20), w=3.1, h=1.1, stroke=RED)
        mqtt = card(sans("MQTT\nstatus / reply", size=20), w=2.9, h=1.1, stroke=TEAL)
        tools = VGroup(led, bjorn, mqtt).arrange(DOWN, buff=0.38)
        tools.move_to(RIGHT * 3.7 + UP * 0.5)
        arrows = VGroup(*[
            Arrow(gate.get_right(), t.get_left(), buff=0.2, stroke_width=3, color=MUTED)
            for t in (led, bjorn, mqtt)])
        self.play(LaggedStart(*[GrowArrow(a) for a in arrows], lag_ratio=0.2),
                  LaggedStart(*[FadeIn(t, shift=RIGHT * 0.2) for t in (led, bjorn, mqtt)],
                              lag_ratio=0.2),
                  run_time=1.2)
        self.wait(1.2)

        # Bjorn result: :22 falls, :2201 holds (the defense gradient)
        res = VGroup(
            mono(":22  weak SSH   →  BREACHED", size=22, color=RED),
            mono(":2201 hardened  →  HELD", size=22, color=GREEN),
        ).arrange(DOWN, buff=0.22, aligned_edge=LEFT)
        resbox = card(res, w=6.4, h=1.5, fill="#10151c", stroke=STROKE)
        resbox.move_to(DOWN * 2.95 + LEFT * 0.4)
        aR = Arrow(bjorn.get_bottom(), resbox.get_top(), buff=0.15, stroke_width=3, color=RED)
        self.play(GrowArrow(aR), FadeIn(resbox[0]), run_time=0.4)
        self.play(Write(res[0]), run_time=0.6)
        self.play(Write(res[1]), run_time=0.6)
        self.wait(7.0)

        self.scene3 = VGroup(hdr, gate, aG, self.skillcall_box, led, mqtt, bjorn,
                             arrows, resbox, aR)
        self.resbox_keep = resbox
        self.play(FadeOut(self.scene3), run_time=0.6)

    # ------------------------------------------------------------ brief back
    def beat_brief_back(self):
        hdr = sans("4 — the Q briefs the result back, in plain English, over MQTT",
                   size=27, color=MUTED).to_edge(UP, buff=0.6)
        topicl = mono("topic:  ME193/q/sam/status", size=22, color=MUTED)
        reply = mono('"Done. Scanned .13, breached the\n weak SSH on :22 and pulled loot.\n The hardened :2201 held."',
                     size=28, color=INK)
        stack = VGroup(topicl, reply).arrange(DOWN, buff=0.35)
        bubble = card(stack, w=9.0, h=3.0, fill=CARD, stroke=TEAL).move_to(ORIGIN)
        self.play(FadeIn(hdr, shift=DOWN * 0.2), run_time=0.5)
        self.play(Create(bubble[0]), Write(topicl), run_time=0.6)
        self.play(Write(reply), run_time=1.1)
        self.wait(6.0)
        self.play(FadeOut(hdr), FadeOut(bubble), run_time=0.6)

    # --------------------------------------------------------------- thesis
    def beat_thesis(self):
        line1 = sans("The model is the brain.", size=46, weight=BOLD, color=INK)
        line2 = sans("Everything else is just a tool it reaches for.", size=34, color=MUTED)
        line2.next_to(line1, DOWN, buff=0.4)
        g = VGroup(line1, line2).move_to(ORIGIN)
        self.play(Write(line1), run_time=1.0)
        self.play(FadeIn(line2, shift=UP * 0.2), run_time=0.7)
        self.wait(3.4)
        self.play(FadeOut(g), run_time=0.8)
        self.wait(0.4)
