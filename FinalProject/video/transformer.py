"""
Video 2 — "How the transformer works" (~3 min, WITH Sam's voiceover).

ME193 final, Bjorn x UNO Q. Built with Manim (ManimCE). LaTeX-free (Pango text).
Section timings track the narration script (kept privately in Sam's vault) so recorded narration lines up.

Render:
    .venv/bin/python -m manim -qh -o transformer.mp4 transformer.py Transformer   # 1080p final
    .venv/bin/python -m manim -ql transformer.py Transformer                        # fast preview
"""
from manim import *

BG     = "#0e1117"
INK    = "#e6edf3"
MUTED  = "#8b949e"
BLUE   = "#2f6feb"
TEAL   = "#2bb3a3"
AMBER  = "#e0912b"
GREEN  = "#2ea043"
RED    = "#d64545"
PURPLE = "#8b5cf6"
CARD   = "#161b22"
STROKE = "#30363d"
MONO, SANS = "Menlo", "Helvetica Neue"
config.background_color = BG

TOKENS = ["break", "into", "the", "SSH", "server", "on", ".13"]
IDS    = ["8921", "1045", "279", "46891", "3538", "389", "13"]
# attention weights FROM "SSH" (idx 3) to each token — thick to break/into/.13
ATTN   = [0.28, 0.22, 0.03, 0.10, 0.12, 0.05, 0.20]


def mono(s, size=26, color=INK, weight=NORMAL):
    return Text(s, font=MONO, font_size=size, color=color, weight=weight)


def sans(s, size=30, color=INK, weight=NORMAL):
    return Text(s, font=SANS, font_size=size, color=color, weight=weight)


def chip(txt, stroke=STROKE, fill=CARD, w=1.5, h=0.8, size=24, tcolor=INK):
    box = RoundedRectangle(width=w, height=h, corner_radius=0.1,
                           stroke_color=stroke, stroke_width=2,
                           fill_color=fill, fill_opacity=1)
    t = mono(txt, size=size, color=tcolor).move_to(box)
    return VGroup(box, t)


def section_label(n, text):
    return sans(f"{n}   {text}", size=26, color=MUTED).to_edge(UP, buff=0.5)


class Transformer(Scene):
    PACE = 3.2  # scale holds so the silent animation ~matches the 3-min narration

    def hold(self, t):
        super().wait(t * self.PACE)

    def construct(self):
        self.s0_hook()
        self.s1_tokens()
        self.s2_embeddings()
        self.s3_attention()
        self.s4_predict()
        self.s5_grounding()
        self.s6_close()

    # ---------------------------------------------------------- t0_hook ~14s
    def s0_hook(self):
        title = sans("How the transformer works", size=58, weight=BOLD)
        sub = sans("turning a sentence into an action — on a 4 GB board, offline",
                   size=26, color=MUTED).next_to(title, DOWN, buff=0.35)
        g = VGroup(title, sub).move_to(ORIGIN)
        self.play(Write(title), run_time=1.2)
        self.play(FadeIn(sub, shift=UP * 0.2), run_time=0.8)
        self.hold(1.5)
        self.play(FadeOut(g), run_time=0.6)

        eng = chip('"break into the SSH server on .13"', stroke=BLUE, w=6.6, h=1.0, size=26)
        eng.to_edge(LEFT, buff=0.7)
        box = RoundedRectangle(width=2.4, height=1.6, corner_radius=0.15,
                               stroke_color=MUTED, stroke_width=2, fill_color=CARD, fill_opacity=1)
        q = sans("?", size=60, color=MUTED).move_to(box)
        black = VGroup(box, q).move_to(ORIGIN)
        js = mono('{"skill":"bjorn_attack",\n "args":{...}}', size=22, color=GREEN)
        jsbox = RoundedRectangle(width=4.2, height=1.6, corner_radius=0.15,
                                 stroke_color=GREEN, stroke_width=2, fill_color=CARD, fill_opacity=1)
        js.move_to(jsbox); jsg = VGroup(jsbox, js).to_edge(RIGHT, buff=0.7)
        a1 = Arrow(eng.get_right(), box.get_left(), buff=0.2, color=BLUE, stroke_width=4)
        a2 = Arrow(box.get_right(), jsbox.get_left(), buff=0.2, color=GREEN, stroke_width=4)

        self.play(FadeIn(eng, shift=RIGHT * 0.2), run_time=0.7)
        self.play(GrowArrow(a1), FadeIn(black), run_time=0.7)
        self.play(GrowArrow(a2), FadeIn(jsg), run_time=0.7)
        self.hold(2.2)
        self.play(Indicate(black, color=PURPLE, scale_factor=1.15), run_time=1.0)
        self.hold(1.5)
        self.play(FadeOut(VGroup(eng, a1, a2, jsg)),
                  black.animate.move_to(ORIGIN).scale(0.9), run_time=0.8)
        self.play(FadeOut(black), run_time=0.6)

    # -------------------------------------------------------- t1_tokens ~28s
    def s1_tokens(self):
        lab = section_label("1", "tokens — the sentence becomes numbers")
        self.play(FadeIn(lab, shift=DOWN * 0.2), run_time=0.5)
        sent = sans("break into the SSH server on .13", size=34)
        self.play(Write(sent), run_time=1.0)
        self.hold(1.0)

        chips = VGroup(*[chip(t, stroke=BLUE, w=max(1.2, 0.34 * len(t) + 0.5), h=0.8)
                         for t in TOKENS]).arrange(RIGHT, buff=0.22)
        chips.scale_to_fit_width(12).move_to(UP * 0.4)
        self.play(ReplacementTransform(sent, chips), run_time=1.2)
        self.hold(2.0)

        # each chip flips to its integer id
        idchips = VGroup(*[chip(i, stroke=TEAL, w=c[0].width, h=0.8, tcolor=TEAL)
                           for i, c in zip(IDS, chips)])
        for ic, c in zip(idchips, chips):
            ic.move_to(c).shift(DOWN * 1.5)
        arrows = VGroup(*[Arrow(c.get_bottom(), ic.get_top(), buff=0.1,
                                stroke_width=2.5, color=MUTED)
                          for c, ic in zip(chips, idchips)])
        self.play(LaggedStart(*[GrowArrow(a) for a in arrows], lag_ratio=0.1),
                  LaggedStart(*[FadeIn(ic, shift=DOWN * 0.2) for ic in idchips], lag_ratio=0.1),
                  run_time=1.6)
        note = sans("word-pieces, each an index into the vocabulary  ·  the model only sees integers",
                    size=22, color=MUTED).to_edge(DOWN, buff=0.7)
        self.play(FadeIn(note, shift=UP * 0.2), run_time=0.6)
        self.hold(3.0)
        self.tok_chips = chips
        self.play(FadeOut(VGroup(lab, idchips, arrows, note)),
                  chips.animate.to_edge(UP, buff=1.0).scale(0.85), run_time=0.8)

    # ---------------------------------------------------- t2_embeddings ~30s
    def s2_embeddings(self):
        lab = section_label("2", "embeddings — each token becomes a vector of meaning")
        self.play(FadeIn(lab, shift=DOWN * 0.2), run_time=0.5)

        # pick the SSH chip, expand to a vector column
        ssh = self.tok_chips[3]
        self.play(Indicate(ssh, color=AMBER, scale_factor=1.2), run_time=0.7)
        nums = ["0.82", "-1.3", "0.04", "1.11", "-0.6", "0.27", "..."]
        col = VGroup(*[mono(n, size=22, color=INK) for n in nums]).arrange(DOWN, buff=0.14)
        colbox = RoundedRectangle(width=1.7, height=col.height + 0.5, corner_radius=0.1,
                                  stroke_color=AMBER, stroke_width=2, fill_color=CARD, fill_opacity=1)
        col.move_to(colbox); vec = VGroup(colbox, col).move_to(LEFT * 4.2 + DOWN * 0.3)
        aV = Arrow(ssh.get_bottom(), vec.get_top(), buff=0.15, color=AMBER, stroke_width=3)
        self.play(GrowArrow(aV), FadeIn(vec, shift=DOWN * 0.2), run_time=0.8)
        self.hold(1.8)

        # collapse to a point in a 2D space where related tokens cluster
        axes = VGroup(
            Line(LEFT * 0.2 + DOWN * 2.2, LEFT * 0.2 + UP * 2.0, color=STROKE),
            Line(LEFT * 0.4 + DOWN * 2.0, RIGHT * 5.2 + DOWN * 2.0, color=STROKE),
        ).shift(RIGHT * 0.5)
        space_lbl = sans("learned meaning-space (2-D sketch)", size=20, color=MUTED)
        space_lbl.next_to(axes, DOWN, buff=0.15)
        pts = {
            "SSH": (RIGHT * 2.2 + UP * 0.9, AMBER),
            "server": (RIGHT * 2.7 + UP * 1.2, INK),
            "network": (RIGHT * 1.8 + UP * 1.3, INK),
            ".13": (RIGHT * 3.1 + UP * 0.6, INK),
            "break": (RIGHT * 1.4 + DOWN * 0.3, INK),
            "poem": (RIGHT * 4.4 + DOWN * 1.4, MUTED),
        }
        dots = VGroup(); labels = VGroup()
        for name, (pos, c) in pts.items():
            d = Dot(pos, radius=0.08, color=c)
            l = mono(name, size=20, color=c).next_to(d, UP, buff=0.1)
            dots.add(d); labels.add(VGroup(d, l))
        self.play(Create(axes), FadeIn(space_lbl), run_time=0.7)
        self.play(TransformFromCopy(vec, labels[0]), run_time=0.8)
        self.play(LaggedStart(*[FadeIn(l, scale=0.6) for l in labels[1:]], lag_ratio=0.15),
                  run_time=1.5)
        note = sans("similar meanings land near each other — 'SSH' sits by 'server', far from 'poem'",
                    size=22, color=MUTED).to_edge(DOWN, buff=0.55)
        self.play(FadeIn(note, shift=UP * 0.2), run_time=0.6)
        self.hold(3.2)
        self.play(FadeOut(VGroup(lab, vec, aV, axes, space_lbl, labels, note, self.tok_chips)),
                  run_time=0.8)

    # ----------------------------------------------------- t3_attention ~48s
    def s3_attention(self):
        lab = section_label("3", "attention — every token weighs every other token")
        self.play(FadeIn(lab, shift=DOWN * 0.2), run_time=0.5)

        row = VGroup(*[chip(t, stroke=STROKE, w=max(1.2, 0.34 * len(t) + 0.5), h=0.8)
                       for t in TOKENS]).arrange(RIGHT, buff=0.25)
        row.scale_to_fit_width(12).move_to(UP * 1.7)
        self.play(FadeIn(row, shift=DOWN * 0.1), run_time=0.7)

        ssh = row[3]
        self.play(ssh[0].animate.set_stroke(AMBER), ssh[1].animate.set_color(AMBER), run_time=0.5)
        focus = sans('working on "SSH" — how much does every other token matter?',
                     size=24, color=AMBER).to_edge(DOWN, buff=1.5)
        self.play(FadeIn(focus, shift=UP * 0.2), run_time=0.6)
        self.hold(1.0)

        # pull SSH down out of the row so the attention lines fan out clearly
        self.play(ssh.animate.shift(DOWN * 2.6), run_time=0.7)

        # a weight label under each other token + a line from SSH to it (width proportional to weight)
        wnums = VGroup(); lines = VGroup()
        for i, (c, w) in enumerate(zip(row, ATTN)):
            if i == 3:
                continue
            col = GREEN if w >= 0.2 else MUTED
            nlab = mono(f"{w:.2f}", size=22, color=col).next_to(c, DOWN, buff=0.3)
            ln = Line(ssh.get_top(), nlab.get_bottom(), buff=0.08,
                      stroke_width=1.5 + 18 * w,
                      stroke_opacity=0.3 + 0.7 * (w / max(ATTN)),
                      color=AMBER)
            wnums.add(nlab); lines.add(ln)
        self.play(LaggedStart(*[Create(l) for l in lines], lag_ratio=0.1),
                  LaggedStart(*[FadeIn(nl) for nl in wnums], lag_ratio=0.1), run_time=2.0)
        note = sans('leans on "break", "into", ".13" — ignores "the". '
                    'that weighing is how words become context.',
                    size=22, color=MUTED).to_edge(DOWN, buff=0.5)
        self.play(FadeOut(focus), FadeIn(note, shift=UP * 0.2), run_time=0.7)
        self.hold(3.5)

        # collapse to a tiny heatmap + "x N layers" (restore SSH into the row)
        self.play(FadeOut(VGroup(lines, wnums, note)),
                  ssh.animate.shift(UP * 2.6), run_time=0.6)
        grid = VGroup()
        import random
        random.seed(7)
        n = len(TOKENS)
        for r in range(n):
            for cc in range(n):
                w = 0.15 + 0.85 * random.random() if cc <= r else 0.0
                sq = Square(side_length=0.42, stroke_color=BG, stroke_width=1,
                            fill_color=AMBER, fill_opacity=w)
                sq.move_to(RIGHT * (cc * 0.44) + DOWN * (r * 0.44))
                grid.add(sq)
        grid.move_to(LEFT * 2.2 + DOWN * 0.3)
        gl = sans("attention matrix\n(who looks at whom)", size=20, color=MUTED).next_to(grid, LEFT, buff=0.4)
        self.play(FadeIn(grid, scale=0.8), FadeIn(gl), run_time=1.0)

        layers = VGroup(*[RoundedRectangle(width=3.2, height=0.6, corner_radius=0.1,
                                           stroke_color=PURPLE, stroke_width=2,
                                           fill_color=CARD, fill_opacity=1)
                          for _ in range(4)]).arrange(DOWN, buff=0.22)
        layers.move_to(RIGHT * 3.2 + DOWN * 0.3)
        llabels = VGroup(*[sans(f"layer {i+1}", size=20, color=MUTED).move_to(layers[i])
                           for i in range(4)])
        self.play(LaggedStart(*[FadeIn(l, shift=UP * 0.15) for l in layers], lag_ratio=0.15),
                  LaggedStart(*[FadeIn(l) for l in llabels], lag_ratio=0.15), run_time=1.2)
        stack_note = sans("stacked many times — each pass sharpens the picture",
                          size=22, color=MUTED).to_edge(DOWN, buff=0.6)
        self.play(FadeIn(stack_note, shift=UP * 0.2), run_time=0.6)
        self.hold(3.0)
        self.play(FadeOut(VGroup(lab, row, grid, gl, layers, llabels, stack_note)), run_time=0.8)

    # ------------------------------------------------------- t4_predict ~30s
    def s4_predict(self):
        lab = section_label("4", "prediction — it outputs one next token, then repeats")
        self.play(FadeIn(lab, shift=DOWN * 0.2), run_time=0.5)

        vecbox = RoundedRectangle(width=2.0, height=1.1, corner_radius=0.1,
                                  stroke_color=AMBER, stroke_width=2, fill_color=CARD, fill_opacity=1)
        vt = mono("final\nvector", size=20, color=AMBER).move_to(vecbox)
        vec = VGroup(vecbox, vt).to_edge(LEFT, buff=1.0)
        self.play(FadeIn(vec), run_time=0.6)

        cands = [("server", 0.55), ("box", 0.20), ("on", 0.12), ("poem", 0.05), ("wipe", 0.02)]
        bars = VGroup()
        for i, (name, p) in enumerate(cands):
            bar = Rectangle(width=0.7, height=max(0.12, p * 5.5),
                            stroke_width=0, fill_color=(GREEN if i == 0 else BLUE), fill_opacity=0.9)
            lab_t = mono(name, size=19, color=INK)
            pct = mono(f"{int(p*100)}%", size=18, color=MUTED)
            col = VGroup(bar, lab_t, pct).arrange(DOWN, buff=0.12)
            bars.add(col)
        bars.arrange(RIGHT, buff=0.5, aligned_edge=DOWN).move_to(RIGHT * 1.6 + DOWN * 0.2)
        aP = Arrow(vec.get_right(), bars.get_left(), buff=0.25, color=AMBER, stroke_width=3)
        hdr = sans("probability over the whole vocabulary", size=22, color=MUTED).next_to(bars, UP, buff=0.5)
        self.play(GrowArrow(aP), FadeIn(hdr), run_time=0.6)
        self.play(LaggedStart(*[GrowFromEdge(b[0], DOWN) for b in bars], lag_ratio=0.12),
                  LaggedStart(*[FadeIn(b[1]) for b in bars], lag_ratio=0.12),
                  LaggedStart(*[FadeIn(b[2]) for b in bars], lag_ratio=0.12), run_time=1.6)
        self.hold(1.5)
        pick = SurroundingRectangle(bars[0], color=GREEN, buff=0.12)
        self.play(Create(pick), run_time=0.6)
        self.hold(1.2)
        loop = sans("append it  →  feed the longer sentence back in  →  predict the next  →  …",
                    size=24, color=INK).to_edge(DOWN, buff=0.7)
        self.play(FadeIn(loop, shift=UP * 0.2), run_time=0.7)
        self.hold(3.0)
        self.play(FadeOut(VGroup(lab, vec, aP, bars, hdr, pick, loop)), run_time=0.8)

    # ----------------------------------------------------- t5_grounding ~35s
    def s5_grounding(self):
        lab = section_label("5", "grounding — it only predicts text, so I shape what's likely")
        self.play(FadeIn(lab, shift=DOWN * 0.2), run_time=0.5)

        # two constraints
        c1 = mono("system prompt:\nlists the exact skills\nit may call", size=22, color=TEAL)
        c1b = RoundedRectangle(width=4.0, height=1.9, corner_radius=0.12, stroke_color=TEAL,
                               stroke_width=2, fill_color=CARD, fill_opacity=1)
        c1.move_to(c1b); C1 = VGroup(c1b, c1).to_edge(LEFT, buff=0.8).shift(UP * 1.3)
        c2 = mono("grammar (GBNF):\nforbids any token that\nbreaks the JSON schema", size=22, color=PURPLE)
        c2b = RoundedRectangle(width=4.0, height=1.9, corner_radius=0.12, stroke_color=PURPLE,
                               stroke_width=2, fill_color=CARD, fill_opacity=1)
        c2.move_to(c2b); C2 = VGroup(c2b, c2).to_edge(LEFT, buff=0.8).shift(DOWN * 1.1)
        self.play(FadeIn(C1, shift=RIGHT * 0.2), run_time=0.7)
        self.play(FadeIn(C2, shift=RIGHT * 0.2), run_time=0.7)
        self.hold(1.5)

        # candidate next tokens; grammar greys the illegal ones
        cands = [("SSHBruteforce", True), ("wipe", False), ("hello", False), ("StealFilesSSH", True)]
        rows = VGroup()
        for name, legal in cands:
            box = RoundedRectangle(width=4.2, height=0.7, corner_radius=0.1,
                                   stroke_color=(GREEN if legal else RED), stroke_width=2,
                                   fill_color=CARD, fill_opacity=1)
            t = mono(name, size=22, color=(INK if legal else MUTED)).move_to(box)
            mark = mono("✓" if legal else "✗", size=24,
                        color=(GREEN if legal else RED)).next_to(box, RIGHT, buff=0.3)
            rows.add(VGroup(box, t, mark))
        rows.arrange(DOWN, buff=0.3).to_edge(RIGHT, buff=1.2)
        hdr = sans("next-token candidates", size=22, color=MUTED).next_to(rows, UP, buff=0.4)
        self.play(FadeIn(hdr), LaggedStart(*[FadeIn(r, shift=LEFT * 0.2) for r in rows],
                                           lag_ratio=0.15), run_time=1.4)
        self.hold(1.5)
        # grey out illegal
        self.play(*[rows[i].animate.set_opacity(0.35) for i, (_, legal) in enumerate(cands) if not legal],
                  run_time=0.8)
        self.hold(1.2)

        # clear the constraints + losing candidates; keep only the legal winner
        self.play(FadeOut(VGroup(C1, C2, hdr, rows[1], rows[2], rows[3])),
                  rows[0].animate.move_to(UP * 1.3), run_time=0.8)

        result = mono('{"skill":"bjorn_attack",\n "args":{"action":"SSHBruteforce", ...}}',
                      size=24, color=GREEN)
        rb = RoundedRectangle(width=7.4, height=1.5, corner_radius=0.12, stroke_color=GREEN,
                              stroke_width=2, fill_color="#10151c", fill_opacity=1)
        result.move_to(rb); R = VGroup(rb, result).move_to(DOWN * 0.3)
        aW = Arrow(rows[0].get_bottom(), R.get_top(), buff=0.15, color=GREEN, stroke_width=3)
        self.play(GrowArrow(aW), TransformFromCopy(rows[0], R), run_time=1.0)
        thesis = sans("the model proposes — a deterministic layer keeps it inside the lines",
                      size=24, color=AMBER).next_to(R, DOWN, buff=0.5)
        self.play(FadeIn(thesis, shift=UP * 0.2), run_time=0.7)
        self.hold(3.2)
        self.play(FadeOut(VGroup(lab, rows[0], aW, R, thesis)), run_time=0.8)

    # --------------------------------------------------------- t6_close ~10s
    def s6_close(self):
        pipe = VGroup(
            chip("tokens", stroke=BLUE, w=2.0),
            chip("attention", stroke=AMBER, w=2.4),
            chip("predict", stroke=GREEN, w=2.0),
            chip("valid skill-call", stroke=PURPLE, w=3.0),
        ).arrange(RIGHT, buff=0.6)
        arrows = VGroup(*[Arrow(pipe[i].get_right(), pipe[i + 1].get_left(), buff=0.1,
                                stroke_width=3, color=MUTED) for i in range(3)])
        grp = VGroup(pipe, arrows).move_to(UP * 0.5)
        self.play(LaggedStart(*[FadeIn(c, shift=RIGHT * 0.15) for c in pipe], lag_ratio=0.2),
                  LaggedStart(*[GrowArrow(a) for a in arrows], lag_ratio=0.2), run_time=1.6)
        line = sans("a next-token predictor, fenced into a command language —\nso you can just talk to the robot.",
                    size=26, color=INK).next_to(grp, DOWN, buff=0.8)
        line.set_width(min(line.width, 11.5))
        self.play(FadeIn(line, shift=UP * 0.2), run_time=0.8)
        self.hold(2.6)
        self.play(FadeOut(VGroup(grp, line)), run_time=0.8)
        title = sans("Bjorn  ×  UNO Q", size=48, weight=BOLD, color=INK)
        self.play(FadeIn(title, scale=0.9), run_time=0.8)
        self.hold(1.4)
        self.play(FadeOut(title), run_time=0.8)
