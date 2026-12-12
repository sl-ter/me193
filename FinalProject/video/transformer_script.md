# Transformer video — narration script (DRAFT for Sam)

**Video 2 of 2.** Target 2:45–3:15, your voiceover. Each section has an `id` (for
recording `voice/<id>.wav` later), the line to say, and the on-screen animation
I'll build to match. Edit the words into your own voice freely — the animation
re-times to whatever you record.

> Running total ≈ 490 words ≈ 3:05 at a normal speaking pace.

---

### `t0_hook` (~0:14)
> "My robot takes a sentence — *scan the network, then break into the SSH server* — and turns it into an actual structured command it can run. No internet, no cloud, all on a tiny Arduino board. The thing doing that is a transformer. Let me show you what's actually happening inside."

*Visual:* the English command drops in on the left; a question-mark "black box" in the middle; the JSON skill-call on the right. Then the black box dissolves to reveal the pipeline we're about to walk.

---

### `t1_tokens` (~0:28)
> "First, the sentence gets chopped into tokens — not quite words, more like word-pieces. 'Scan', 'the', 'network' — each one becomes a number, an index into the model's vocabulary. The model never sees letters; it only ever sees these integers."

*Visual:* the sentence splits into token chips; each chip flips to show its integer ID. A few sub-word splits (e.g. "break" + "into") to make the point.

---

### `t2_embeddings` (~0:30)
> "Each of those numbers gets looked up as a vector — a long list of numbers that's the model's learned 'meaning' for that token. You can picture it as a point in space, where tokens that mean similar things land near each other. So right from the start, 'SSH' and 'network' sit closer together than 'SSH' and, say, 'poem'."

*Visual:* each token chip expands into a column of numbers (a vector), then collapses to a dot in a 2-D space; related tokens cluster.

---

### `t3_attention` (~0:48)
> "Now the important part — attention. At every position, each token gets to look at every other token and decide how much each one matters to it. When the model is working on 'SSH', it leans hard on 'break into' and on the address '.13', and basically ignores 'the'. That weighing is how a flat list of words becomes *context* — the model figures out that this is an instruction to attack a specific host. Stack that up over many layers, and each pass sharpens the picture."

*Visual:* a grid of tokens; from the "SSH" token, weighted lines fan out to every other token, thickness = attention weight (thick to "break into" and ".13", thin to "the"). Then show it as a small attention heatmap, and a stack of layers refining.

---

### `t4_predict` (~0:30)
> "After all that, the model does exactly one thing: it predicts the next token. It turns its final vector into a probability for every token in the vocabulary, and picks the likely one. Then it sticks that token on the end and does the whole thing again — token by token — which is how it writes out a whole answer."

*Visual:* final vector → a bar chart of probabilities over candidate tokens → highest one gets appended; loop arrow back to the start (autoregression).

---

### `t5_grounding` (~0:35)
> "Here's the catch, and it's the whole design: the model never actually *does* anything — it only predicts text. So I shape what 'likely' means. One, a system prompt that lists the exact skills it's allowed to call, so the natural next tokens are a skill-call. Two, a grammar that literally forbids any token that would break the format. The most likely next token is always a valid command — the model proposes, and a deterministic layer makes sure it can't color outside the lines."

*Visual:* the probability bars reappear, but a GBNF "grammar" gate greys out every token that isn't legal JSON; what survives assembles into the `{"skill":"bjorn_attack",...}` call. Tie back to "model proposes / layer disposes."

---

### `t6_close` (~0:10)
> "And that's the trick. A next-token predictor, small enough to fit on the board and fenced into a command language, is what lets you just *talk* to the robot."

*Visual:* pull back to the full one-line pipeline: tokens → attention → predict → valid skill-call → the Q acting. Fade to the project title.

---

## Notes for Sam
- Everything here matches the "How the model actually turns a sentence into an action" section already in the Notion doc, so the video and the writeup tell the same story.
- If you want it shorter (closer to 2:30), the easiest cut is `t2_embeddings` down to two sentences.
- **Adding your voiceover:** the animation is already built and timed to the section estimates above, so read at a natural pace and it should line up. Record either one continuous track (`voice/narration.wav`) or one clip per section. I mux it onto the silent `transformer.mp4` with ffmpeg and nudge any section hold (the `self.hold(...)` values / the `PACE` constant) that drifts, then re-render. Tell me when a recording's ready.
