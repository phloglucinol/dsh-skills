# Drafting constraints for a spec→SVG generator of paper-style neural-network architecture figures

Evidence base: 27 published architecture figures (19 papers) downloaded on 2026-11-28, rendered at 288 dpi and
measured pixel by pixel (see `README.md` for sources and tools; crops in `figs/`, blow-ups in `figs/details/`,
automatic box reports in `figs/_reports/`). The goal is a list of rules a generator can *check automatically* so that
its output looks like these figures, with particular attention to four defects reported in our prototype:

(a) small gray dimension labels partly buried under boxes, (b) a horizontal line ending at the arrowhead of a vertical
arrow (T-junction into an arrowhead), (c) the ⊕ plus sign not filling its circle, (d) crowded / untidy overall look.

---

## 0. Method and units

* Each figure was cut out of the arXiv PDF with PyMuPDF at zoom 4 (**288 dpi, 4 px = 1 pt** of the printed page) and
  inspected with the image viewer. Geometry was then measured from the pixels: fill-colour connected components
  (`_tools/report.py`, `measure.py boxes`) give block rectangles; dark-pixel run lengths along rows/columns
  (`measure.py row|col`) give strokes, gaps, arrowheads, circle diameters and label offsets. Numbers below are in
  **px of the 288-dpi crops**; "pt" is the size in the printed paper. Values marked "≈" or "visual" were read off
  the image, not scanned.
* Ratios are normalised to **h1 = height of a one-line block** of the same figure (the module), **s = arrow stroke**,
  **t = cap height of block labels**, **ta = cap height of annotation text**, **Lh/Wh = arrowhead length/width**.
* Stroke weights in pt are the printed weights: 5 px = 1.25 pt, 4 px = 1 pt, 3 px = 0.75 pt, 2 px = 0.5 pt.

Cross-figure summary (all px at 288 dpi; "—" = element not present):

| figure | h1 | block w | stub gap | arrow gap | bypass offset d | ⊕ D (D/h1) | cross / inner D | head L×W | stroke s | label cap t | annotation |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 Transformer Fig.1 | 32 | 200 | 8–10 (0.28 h1) | 40–79 (0.5–1.0 h_sub) | 51 (1.6 h1; 0.66 h_sub) | 32 (1.00) | 0.83 | 14×13 | 4–5 | 22 | none |
| F2 Transformer Fig.2 | 42 | 113–178 | — | 40–43 (0.95 h) | V lane ≈ 60 from K arrow | — | — | ≈12×10 | 4–5 | 26 | none |
| F3 ViT Fig.1 | 48 | 192 | 13 (0.27 h1) | 34–46 (0.75 h1) | 15 (0.31 h1; 0.21 h_sub) | 52 (1.08) | 0.43 | 20×14 / 10×13 | 3 | 19–20 | black, cap 15 (0.79 t) |
| F5 BERT Fig.2 | 65 | 92 | — | 35–62 (0.54–0.95 h) | — | plain "+" 25×19 | — | — | 2 (border) | 22 | — |
| F6 LDM Fig.3 | ≈ 40 | 58–241 | — | ≈ 20–40 | — | small ⊕ (visual) | ≈ 0.6 | ≈ 12×10 | 3 | 14–22 | gray/black 13–18 px (≈ 4.5–6 pt in print) |
| F8 PaiNN Fig.2 | 54 | 148 | — | 37 (0.68 h) | rails (nodes on the line) | 48 (0.89) | 0.57 | 13–16 × 12 | 3–4 | 24 | **gray ≈ #8a8a8a**, cap 19 (0.79 t), 8–14 px from the line |
| F9 DimeNet Fig.4 | 42–47 | 143–148 | 3 (flush repeat) | ≈ 50 | 13 (0.28 h) | 43 (0.95) | 0.39 | ≈ 10×8 | 1–2 | 20 | black math, same size |
| F10 Graphormer Fig.1 | 40–45 | 104–215 | — | 28–30 (0.70 h) | — | 25 (0.60) | 0.62 | ≈ 10×8 | 2–3 | 28 (bold) | math labels |
| F13 MEGAN Fig.1 | 58 (pill) | 407–415 | — | 32 (0.55 h) | — | — | — | ≈ 14×10 | 3 | 34 | labels above arrows |
| F15 ResNet Fig.5 | 46 | 193 | — | 46 (1.0 h) | smooth curve, ≈ 185 px wide | 32 (0.70) | 0.56 | 10×8 | 2 | 18 | black "relu"/"64-d", cap 15–18 |
| F16 U-Net Fig.1 | bars 5 px wide | — | — | — | — | — | — | thick 8–10 px | 8–10 | 22 | **gray #7f7f7f**, digit 15 (0.68 t), 4 px above / 3–4 px beside |
| F17 Swin Fig.3 | 47 | 50–150 | — | 35–66 (horizontal) | 32 (0.68 h1) | 38 (0.8) | 1.00 | 13–15 × 12 | 3–4 | 24 | black math above containers, 16 px (0.67 t) clear |
| F12 Graph2SMILES Fig.1 | ≈ 50 | — | — | — | — | — | — | ≈ 12×10 | 2–3 | 15 | black labels straddling arrows, 5–7 px clear |

---

## 1. Per-figure observations

Numbered points follow the requested dimensions: 1 block geometry, 2 spacing rhythm, 3 arrows, 4 N× notation,
5 ⊕, 6 text, 7 fan-out, 8 what makes it clean.

### F1 — Transformer, Fig. 1 (Vaswani et al. 2017)  `figs/transformer_fig1.png`, `figs/details/transformer_fig1_*.png`

Depicts: an encoder column (left) and a decoder column (right), each wrapped in an N× container; flow bottom → top;
every sub-layer has a residual bypass into its "Add & Norm"; ⊕ after the positional encoding; three-way fan-in under
each attention block; the encoder output feeds the decoder's attention.

1. **Geometry.** All 14 blocks have the identical interior width 200 px (50 pt); heights 32 px (1 line), 77 px (2 lines),
   110 px (3 lines) → h/w 0.16 / 0.39 / 0.55. Corner radius ≈ 10 px outer (0.05 w). Fills (as rendered in the PDF):
   blue #c2e8f7 (Feed Forward), orange #ffe2bb (attention), yellow-green #f2f4c1 (Add & Norm), green #cce7cf (Softmax),
   lavender #dbdfef (Linear), pink #fce0e1 (Embedding), gray #f3f3f4 (N× containers) — the draw.io default pastels.
   Borders pure **black, 5 px (1.25 pt)**, i.e. as heavy as the arrows.
2. **Spacing.** Sub-layer → its own Add & Norm: **8–10 px (0.28 h1, 0.12 h_sub)** — a stub with no arrowhead.
   Add & Norm → next sub-layer: 40 px (decoder) / 79 px (encoder) = 0.5–1.0 h_sub. Softmax → Linear 41 px,
   Linear → container 49 px, Embedding → ⊕ 37 px. Container padding 17–20 px (0.55–0.6 h1) on top and on the
   lane-free side, 69–74 px on the side that carries the bypass lane. The two containers are 51 px (1.6 h1) apart and
   the encoder→decoder line runs down the middle of that gap (24 px from each).
3. **Arrows.** Stroke 4–5 px (1.0–1.25 pt) black; filled heads 14 px long × 13 px wide (3 s × 2.8 s; 0.44 h1); tips
   touch the block border; all trunk arrows collinear on the block centre (x = 308 / 618). No two arrows share a
   segment. **Residual:** the tap-off is a plain T on the trunk 34–38 px below the sub-layer's bottom edge (≈ mid-gap)
   and **22 px (1.6 Lh) above the base of the arrowhead** that enters the sub-layer; the route goes to the lane, runs
   up, turns in and enters the Add & Norm block's side edge **at mid-height** with a filled head. Lane offset from the
   block edge 51 px in the encoder / 48 px in the decoder (0.66 h_sub = 1.6 h1), 13–18 px from the container's inner edge; corner radius ≈ 20 px (0.6 h1).
   Encoder lanes are on the left, decoder lanes on the right (mirrored). **Cross-column:** the encoder output leaves the
   container's top centre, runs up/right and down between the containers, then horizontally at mid-gap height into the
   decoder, where it feeds the left and right arrows of the attention fan; it crosses the decoder trunk **once**
   (plain crossing, no dot).
4. **N×.** "N×" sits outside the container on the lane-free side, 29–31 px (0.9–1.0 h1) from the border, cap height
   25 px (1.1 t), regular weight, black, vertically centred on the lower sub-layer. Container: rounded rectangle
   (r ≈ 22 px = 2.2 × block radius), gray fill, black 5-px border.
5. **⊕.** One per column on the trunk: outer diameter 32 px (**1.0 h1**), stroke 3 px (0.75 pt = 0.6–0.75 s), white
   fill; cross 22–23 px long = **0.83 of the inner diameter** (0.69 of D), stroke 2–3 px, arms equal; the positional-
   encoding symbol (circle D ≈ 70 px) joins from the side by a head-less connector; gaps 37 px below / > 100 px above.
6. **Text.** One sans family (Verdana-like); cap height 22 px (5.5 pt in print ≈ 7.6 pt font; 2.4 % of the figure
   width); the same size, weight and colour (black) for block labels, "N×", "Inputs", "Positional Encoding"; two-line
   pitch 37 px (1.6 t); no dimension labels; external labels keep ≥ 18 px from any line.
7. **Fan-out.** Three arrows enter the bottom of each attention block at −57, 0, +58 px from the centre (22 / 50 / 78 %
   of w), joined by a horizontal bus bar 47 px below the block with rounded corners (r ≈ 15 px); above the block the
   three arrows merge into one trunk **without** arrowheads at the merge.
8. **Cleanliness.** Seven pastels + one gray + black ink only; everything on two vertical axes; orthogonal routes with
   one corner radius for blocks and one for bypasses; a single crossing in the whole figure; block colour encodes the
   block's role and is used consistently in both columns.

### F2 — Transformer, Fig. 2  `figs/transformer_fig2.png`

Depicts: (left) scaled dot-product attention as a vertical chain MatMul → Scale → Mask (opt.) → SoftMax → MatMul with
Q, K entering the first MatMul and V bypassing to the second; (right) multi-head attention = h stacked copies of
Linear → one wide "Scaled Dot-Product Attention" → Concat → Linear.

1. Widths are fitted to the label (Scale 113, MatMul 162–174, SoftMax/Mask 178 px) — an exception to the one-width
   rule; heights uniform 42–43 px (h/w 0.24–0.37); r ≈ 8 px; same palette as F1 (green SoftMax, pink Mask, yellow Scale,
   lavender MatMul/attention, gray Linear); black 5-px borders.
2. Vertical gaps 40–43 px (0.95 h); right panel: three Linear columns at pitch ≈ 140 px (≈ 30 px between 110-px blocks).
3. Arrows 4–5 px, filled heads ≈ 12 × 10 px (low-resolution raster in arXiv). Q and K enter the first MatMul at the
   quarter points of its bottom edge; V runs up a straight lane ≈ 60 px to the right of the K arrow and enters the
   second MatMul at its lower right. (A small ⊕ on a side branch left of the Mask block cannot be resolved reliably at
   this resolution and is not used as evidence.)
4. No container; the repeat count is expressed by **stacked cards**: 2 gray outline copies of each Linear block offset
   ≈ 12 px (0.11 w) up and to the right, plus a thin depth bracket labelled "h" at the right of the attention block.
5. — 6. Labels regular (not bold), cap ≈ 26 px; Q/K/V in a lighter math face ≈ 34 px; black.
7. Three arrows enter the wide attention block at 1/6, 1/2, 5/6 of its width and one arrow leaves its top centre;
   Concat and Linear are centred on that axis.
8. Two-panel composition with a 1 : 2 width ratio; the stack on the left and the fan on the right share the same
   vertical centre line.

### F3 — ViT, Fig. 1 (Dosovitskiy et al. 2021)  `figs/vit_fig1.png`, `figs/details/vit_fig1_plus.png`

Depicts: left = horizontal pipeline image → Linear Projection → patch embeddings → Transformer Encoder → MLP Head →
class; right = detail of the encoder (pre-norm: ⊕ over MHA and MLP, residual on the right).

1. Encoder panel: all blocks 192 px wide (48 pt); one-line height 48 px (h/w 0.25), two-line 70 px (0.36); corner
   radius 9–14 px (0.05–0.07 w). Left panel: "Transformer Encoder" collapsed block 657 × 166 (h/w 0.25), "MLP Head"
   106 × 77, "Linear Projection of Flattened Patches" 556 × ≈ 50, "Class" pill 83 × 173 (r = w/2), patch pills 18 × 61.
   Fills: pink #fbe0df, orange #ffd1a3, yellow #ffeba8, green #c6e7ab, blue #c0e3f6, lavender #d0bbd1, gray #e4e4e4;
   black borders 2–3 px (0.5–0.75 pt).
2. Gaps: ⊕ → MLP 13 px (0.27 h1, stub), MLP → Norm 34–38 px (0.75 h1), Norm → ⊕ 18 px (0.38 h1), ⊕ → MHA 15 px,
   MHA → Norm 44–46 px (incl. the fan bus 31 px below the block), Norm → container bottom 11 px, container →
   "Embedded Patches" 9 px. Container padding 26–29 px on the left (0.55 h1), 11–14 px top/bottom, 52 px on the lane
   side; radius ≈ 10 px.
3. Arrows: stroke 3 px (0.75 pt); trunk heads 20 × 14 px, pipeline heads 10–11 × 13 px (stubby); ten parallel
   arrows (tokens 0*–9) into/out of the Linear Projection with pitch ≈ 63 px (hand-placed, ± 3 px). **Residual:** lane 15 px from
   the block edge (0.31 h1, 0.21 h_sub) and 31 px from the container's inner edge; corner radius ≈ 12 px; taps are
   plain T's on **head-less** trunk segments at the midpoint of the gap (e.g. between Norm and ⊕); re-entry arrow into
   the ⊕ from the right at mid-height, tip on the circle.
4. **"L×" sits inside the container**, top-left corner, inset 15–16 px (0.3 h1) from both borders, cap 18 px (0.95 t),
   regular, black.
5. ⊕: outer D 51–53 px (**1.08 h1**), stroke 3 px (= s), cross only 20 px = **0.43 of the inner diameter** — the
   plus is small for its circle (the opposite extreme to F1/F17).
6. Serif labels (Palatino-like), cap 19–20 px (4.8 pt in print ≈ 6.6 pt font; 1.5 % of the figure width), regular;
   panel titles bold, cap ≈ 26 px (1.3 t); the only annotation ("* Extra learnable [class] embedding") is a smaller
   sans (cap 15 px = 0.79 t), black, placed in empty space left of the pipeline.
7. Three arrows enter the MHA block at 22 / 49 / 79 % of its width from a bus bar 105 px long; merge above without heads.
8. Everything in the right panel is centred on one axis; the left panel is a single left-to-right chain with equal
   block heights; six pastels + gray; no crossings.

### F4 — BERT, Fig. 1 (Devlin et al. 2019)  `figs/bert_fig1.png`

Depicts: pre-training (left) and fine-tuning (right) panels, each a rounded gray panel containing the blue "BERT"
rectangle, token cells below, embedding cells inside the bottom of the blue box, output cells inside the top, and
task-specific arrows/labels.

1. Panels #efefef, radius ≈ 70 px (large), thin black border; BERT box #c9daf8, 647 × 276 px (left) and 844 × 276
   (right), **4 px black border**; token cells 68–78 × 41–42 px (pink #f4cccc), embeddings 68–78 × 41 px
   (green #d9ead3, yellow #ffd966), thin borders with a soft drop shadow; "BERT" label centred, cap ≈ 44 px.
2. Cell gaps ≈ 10–12 px (0.25 h); cells sit 17–22 px inside the blue box; between panels ≈ 15 px (panels overlap in
   the right group to show weight sharing).
3. Arrows are **block arrows**: hollow gray outline (shaft 22 px wide, ≈ 41 px long, head ≈ 36 px wide) for the
   token/embedding flow, filled red for outputs, filled blue for inputs; dashed gray arrows with filled gray heads
   (dash ≈ 12 px, gap ≈ 8 px) link the two panels. Sentence captions connect to their token cells with thin elbow
   lines ending in small ticks (no heads).
4. No N×. 5. No ⊕. 6. Arial-like sans; token labels cap ≈ 22 px in 41-px cells (0.54); task labels ("NSP", "Mask LM")
   and sentence captions cap ≈ 26 px; panel captions ("Pre-training", "Fine-Tuning") cap ≈ 40 px (≈ 1.8 ×); black.
7. Fan-out = three separate output arrows from the top of the BERT box to three task labels; fan-in = several arrows
   from token cells into the bottom of the box.
8. Two identical compositions side by side (same vertical order of rows in both panels); a small palette used with a
   fixed meaning (pink = tokens, yellow/green = embeddings, red = outputs, blue = inputs); big rounded panels group
   the content.

### F5 — BERT, Fig. 2  `figs/bert_fig2.png`

Depicts: input representation = token + segment + position embeddings, as a table of cells.

1. Cells 92 × 65 px (h/w 0.71), thin 2-px (0.5 pt) black borders, corner radius ≈ 6 px; fills pink #f4cccc, yellow
   #fff2cc, green #b6d7a8, gray #f3f3f3; the special tokens ([CLS], [SEP]) have a clipped top-right corner.
2. Horizontal gap 11 px (0.12 w); row pitch 114.5 px; vertical gaps 35 / 51 / 62 px (0.54–0.95 h) — each sized to the
   label beside it; the left label column is 150 px wide with two-line labels (pitch 29 px).
3. No lines between cells; the sums are plain **bold "+" glyphs** (25 × 19 px, stroke 6–7 px = 0.29–0.38 h) centred on
   the cell column axis, between rows.
4. — 5. (plain "+", see 3.) 6. Sans, cap ≈ 22 px; labels left-aligned, regular, black; subscripts smaller.
7. — 8. A pure grid: every cell the same size on a fixed pitch; colour = row meaning; a thick rule separates the
   "Input" row from the embedding rows.

### F6 — Latent Diffusion, Fig. 3 (Rombach et al. 2022)  `figs/ldm_fig3.png`  (negative example for legibility)

Depicts: pixel space (E, D), latent space (diffusion process, denoising U-Net with four cross-attention blocks,
switch, skip connections), conditioning (semantic map / text / representations / images → τθ).

1. draw.io palette with darker same-hue borders (orange block #ffe6cc with #d79b00 border, green #d5e7d4 with
   #82b366): cross-attention blocks 58 × 75 px (h/w 1.29), tensor bars 19 × 92 px (r ≈ 4), trapezoid encoder/decoder,
   nested rounded containers (r ≈ 15–25 px).
2. Cross-attention blocks in a row with 28–29 px gaps inside the U-Net (50 px at the centre); containers nested three
   levels deep with ≈ 10–20 px padding.
3. Strokes 3 px (0.75 pt) black; small filled heads ≈ 12 × 10 px; skip connections as **light gray dashed arrows**;
   a loop arrow annotated "×(T−1)" in 13-px text; several lines cross inside the U-Net.
4. Repeat count as free text ("×(T−1)") next to a loop arrow, no container label.
5. A small ⊕ (visual) on the time-shift loop.
6. Container titles bold (cap 18–23 px), block labels 20–22 px, tensor labels (z, z_T) in math ≈ 18–20 px, legend
   labels 17 px, the annotation 13 px. At the printed width of 239 pt this is ≈ 6 pt for labels and **≈ 4.5 pt for
   the annotation — below any comfortable reading size**; this is the main reason the figure looks busy.
7. One trunk fans into the four cross-attention blocks through a switch block; conditioning fans into all four.
8. The alignment (bars on fixed x positions, blocks in one row) is good, but the small type, the dashed and solid
   arrows of similar weight, and the crossings make it the least legible figure of the set.

### F7 — DDPM, Fig. 2 (Ho et al. 2020)  `figs/ddpm_fig2.png`

Depicts: directed graphical model x_T → … → x_t → x_{t−1} → … → x_0 with a dashed reverse arrow q(x_t | x_{t−1}).

1. Latent nodes: circles D ≈ 95 px, gray fill #bfbfbf (x_0 white), black 3-px border; no rectangles with text.
2. Node spacing ≈ 70 px between arrow ends; "· · ·" ellipses for the omitted steps.
3. Arrows 3 px with **open** heads; the reverse transition is a dashed curved arrow with an open head.
4. — 5. — 6. Bold serif node labels (x_T, cap ≈ 36 px) centred in the circles; transition probabilities in math
   italic (≈ 28 px) placed above the forward arrows and below the reverse arrow, ≥ 8 px clear of every line.
7. — 8. One row, one node size, one arrow style; labels never touch lines.

### F8 — PaiNN, Fig. 2 and Fig. 1 (Schütt et al. 2021)  `figs/painn_fig2.png`, `figs/painn_fig1.png`

Depicts: (a) alternating message/update blocks with two rails (scalar s, vector v) and residual additions;
(b) message block: φ(W(RBF · f_cut)) split into Δs and Δv; (c) update block with U●, V●, ⟨·,·⟩₂ and splits.

1. Panels: flat orange #ffb37e (564 × 611 px) and yellow #ffeda8 (448 × 613 px), **square corners**, black 3-px
   border; blocks white, r ≈ 5 px, black 3-px (0.75 pt) border: "W ● +b" 148 × 54 (h/w 0.36), "SiLU" 90 × 48,
   "split" 148 × 54; small blue blocks (#a8edff) in (a).
2. Vertical gap 37 px (**0.68 h**) between consecutive blocks; the arrow (head 13–16 px) leaves ≈ 20–24 px of free shaft;
   nodes on the left rail at 70–90 px pitch.
3. Arrows 3–4 px, filled heads 13–16 × 12 px; thick black "rails" run vertically through the panels and pass through
   the nodes (circle nodes on the line); side inputs enter nodes horizontally with the tip on the circle; the
   weight lines labelled φ / W enter from the right with an arrowhead. No bypass offsets (residuals are the rails themselves).
4. No N×; repeat structure is drawn literally in (a) (three message/update pairs, the last one dotted).
5. Nodes: circles D = 48 px (**0.89 h1**), stroke 3 px; ⊕ with a 24-px cross (**0.57 of the inner diameter**),
   stroke 2–3 px; ⊙ with an 11-px dot (0.23 D); ○ empty; Σ_j labelled inside.
6. Sans, block labels cap ≈ 24 px (0.44 h); panel names bold, bottom-right inside ("message", "update"); panel
   letters bold outside the top-left corner. **Dimension labels ("128", "20", "384", "256") are gray (≈ #8a8a8a),
   cap ≈ 19 px (0.79 t), and sit beside the arrow in the inter-block gap, 8–14 px (≈ 0.5 ta) from the line and
   ≥ 8 px from the next block** — never on the line, never under a box. Operation names (φ, W, a_vv) are black math
   text beside the arrow. In Fig. 1 the gray math annotations (‖r12‖ = ‖r13‖, cos α213) likewise sit beside the
   arrows with ≈ 10 px clearance.
7. Split = one output of "split" feeding two rails with two separate arrows that leave at a T on a straight segment;
   merge = two arrows entering a ⊕ from above and from the right.
8. Flat tinted panels do the grouping (no nested boxes); white blocks on a saturated tint give high figure/ground
   contrast; three text roles (black block label, black math, gray number) are never confused.

### F9 — DimeNet, Fig. 4 and Fig. 1 (Klicpera et al. 2020)  `figs/dimenet_fig4.png`, `figs/dimenet_fig1.png`

Depicts: left: Embedding → 6 × Interaction with input/output buses and Σ; middle: residual block detail; right:
directional message passing with a residual block and output layer.

1. Blocks 143–148 × 42–47 px (h/w ≈ 0.3), white, r ≈ 8 px, thin 1–2 px (0.4 pt) black border; containers: green
   #b3e1d5 (280 × 323), blue #b2d5e7 (547 × 590) with nested light blue #e5f1f7, pink #efd6ea "Residual" blocks,
   orange #f5ddb4 "Output"; text cap 20 px (0.45 h).
2. The six "Interaction" blocks are **stacked flush** (shared borders, pitch 43 px); buses run 130 px to the left and
   right of the stack as nested elbows with 6–7 px pitch, each with an arrow into the block's edge midpoint (elbow pitch is a visual
   estimate); in the residual panel the gap between the first blocks is ≈ 50 px (visual) and the two σ(W□+b) blocks
   are flush.
3. Strokes 1–2 px (TikZ default 0.4 pt), small filled heads ≈ 10 × 8 px. **Residual:** the bypass leaves the trunk
   above the first block, runs down the right side **13 px from the block edge and 14 px from the container border**
   (the lane is centred in the padding), and enters the ⊕ from the right with its tip on the circle.
4. Repeat is written literally (six Interaction boxes) or as text inside the block ("σ(W□+b)" twice).
5. ⊕ D ≈ 43 px (0.95 h), stroke 2 px; cross 16 px long = **0.39 of the inner diameter** (thin, small); bypass head 12 × 8 px.
6. Serif (Computer Modern); block labels regular; group titles bold, large ("Model:", "Residual:", cap ≈ 34 px);
   math labels (h_j, m_ji, t_i) placed above the arrows at the container's top edge, outside the blocks.
7. Fan-in: every Interaction block receives its own arrow from the bus; outputs are collected by a second bus into a Σ node.
8. Each sub-diagram is a self-contained column with aligned block widths; thin lines and pastel panels give a light
   look; the nested containers never overlap.

### F10 — Graphormer, Fig. 1 (Ying et al. 2021)  `figs/graphormer_fig1.png`

Depicts: Transformer attention stack with Q, K, V Linear layers, plus the three encodings (spatial, edge, centrality)
that are added to the node features.

1. Blocks: MatMul 215 × 45, SoftMax 167 × 41, Scale 147 × 40, Linear ≈ 104 × 36 (h/w 0.19–0.26), r ≈ 8 px; fills
   #d9e7fb (blue), #d5e7d4 (green), #fff1cc (yellow), #cc99ff (purple) with **coloured borders of the same hue**
   (3 px); labels **bold**, cap ≈ 28 px (0.65 h).
2. Vertical gaps 30 px and 28 px (**0.70 h**); the SoftMax → Scale gap is 84 px because it hosts the ⊕ node.
3. Arrows 2–3 px black, filled heads ≈ 10 × 8 px; Q, K, V enter their Linear blocks from below at the block centres; a
   long horizontal line at the ⊕'s height joins the V lane to the ⊕ (tip on the circle) and the ⊕'s output returns
   to the trunk between MatMul and Scale (visual).
4. "h copies" = stacked gray outline copies behind each Linear block, offset ≈ 10 px.
5. ⊕ small and gray: D = 25 px (**0.60 h**), stroke 2 px, cross 13 px (0.62 of the inner diameter) — the weakest
   element of the figure.
6. Sans bold for block names; math italic for Q, K, V, v_i (cap ≈ 28–34 px); matrix row/column headers above and
   left of the tables with ≈ 8 px clearance; titles ("Spatial Encoding") bold below the matrices.
7. The encoding matrices feed the attention stack through elbow lines with rounded corners (visual).
8. A thin outer frame; two clearly separated halves (model | encodings) with a brace; wide white margins.

### F11 — MPNN, Fig. 1 (Gilmer et al. 2017)  `figs/mpnn_fig1.png`

Depicts: molecule → (DFT, slow) vs (Message Passing Neural Net, fast) → targets.

1. Rectangles with gray fill #b3b3b3 (240 × 92 and 500 × 200 px) and black 2–3 px borders, square corners; a gray
   circle D ≈ 205 px holding the molecule.
2. Generous spacing (≈ 60–80 px) between the three elements.
3. Arrows 2–3 px with **open** heads, orthogonal with rounded corners.
4. — 5. — 6. Computer Modern; "DFT" and "Targets" ≈ 44 px; the block name is inside the block at its top-left;
   the annotation "~10³ seconds" sits beside the DFT block at the same size as the block text, black.
7. — 8. Three elements, two arrows, one fill colour; the inside of the MPNN block shows three molecular-graph
   snapshots separated by white block arrows (time flows left → right).

### F12 — Graph2SMILES, Fig. 1 (Tu & Coley 2022)  `figs/graph2smiles_fig1.png`

Depicts: top row: SMILES → molecular graphs → graph encoding → encoder-decoder attention → autoregressive decoding;
bottom: detail of the graph encoding (atom/bond features, D-GAT, global attention, positional embedding) and the
decoding steps (helper / output).

1. Yellow trapezoids #ffe599 (wide side = tokens, narrow side = context; 50–82 × 90–92 px) for D-GAT / Global attn. /
   Decoder; feature tables as grids of 24–25 px cells; dashed rounded containers (radius ≈ 50 px) in blue (encoder) and
   green (decoder) with matching coloured bold titles centred on the top edge.
2. Top-row gaps 70–80 px; the bottom containers are 40 px apart; feature-vector bars are stacked with 8–10 px gaps.
3. Gray thin arrows (#595959, 2–3 px) with small filled heads; all horizontal in the top row, short vertical arrows
   between tables in the detail; a fork from one input to two inputs (atom features + bond features) drawn as two
   separate diagonal-free elbows.
4. No N× (repeat shown as columns of token bars with "…").
5. — 6. Sans (Arial-like); block labels bold, cap ≈ 24 px; **arrow labels straddle the arrow**: line 1 above the
   line (7 px clear), line 2 below it (5 px clear), black, same size as block names; row indices of the tables are
   small (≈ 14 px) and sit left of the table with ≈ 34 px clearance; dimension-like text is never placed on a line.
7. Three parallel inputs (atom features, bond features, pairwise distances) converge on the D-GAT module with one
   arrow each; decoding shown as a column of helper tokens with
   dashed feedback arrows and output tokens with solid arrows.
8. Two rows with a common left/right margin; containers align with the columns above; colour is used only for
   module type (yellow) and the two dashed containers.

### F13 — MEGAN, Fig. 1 (Sacha et al. 2021)  `figs/megan_fig1.png`

Depicts: four sequential edit steps as four columns; each column is a vertical stack Embedding → (Encoder) → Decoder
with a molecule below and the predicted edit above.

1. Pills (r = h/2) 407–415 × 58 px (h/w 0.14), border 3 px black; green #b6d7a8 (Decoder), blue #a4c2f4 (Encoder,
   first column only), yellow #ffe599 (Embedding); labels centred, cap ≈ 34 px (0.59 h).
2. Vertical gap 32 px (**0.55 h**); columns at a pitch of ≈ 453 px (46 px between columns).
3. Arrows 3 px, filled heads ≈ 14 × 10 px; vertical arrows in the gaps, short horizontal arrows between columns in
   the Decoder row.
4. Steps are separate columns (no N×). 5. —
6. Sans; edit descriptions above the arrows in two centred lines (black, cap ≈ 26 px); captions under the molecules.
7. — 8. A strict grid (4 columns × 3 rows); identical pill sizes; one colour per layer type.

### F14 — 3D Infomax, Fig. 1–3 (Stärk et al. 2022)  `figs/infomax3d_fig1.png`, `infomax3d_fig2.png`, `infomax3d_fig3.png`

1. Fig. 1 is a three-column table (Setting | Approaches | Result) with blue (#185ebd) 2–3 px borders and ≈ 25 px
   cell padding; Figs. 2–3 are xkcd-style sketches: orange (#ff963e) 5-px outlined rectangles ("2D Net" ≈ 230 × 72 px, "3D Net" ≈ 305 × 74 px) without fill, orange label text of the same weight.
2. Generous white space; a dotted vertical separator (blue dots, pitch ≈ 32 px) between the two sub-panels.
3. Hand-drawn arrows (orange dotted fans from graph to embedding, green/red double arrows for positive/negative
   pairs); arrow tips open.
4. — 5. — 6. Cyan hand-written panel titles ("1. maximize MI", "2. property"); labels z^a, z^b, f^a, f^b in matching
   colours beside the elements; numerals 1/2/3 beside each input.
7. Fan-in: dotted lines from every atom to the embedding bar (an attention metaphor).
8. Symmetric two-column composition; each colour belongs to one network (cyan = 2D, blue = 3D, orange = blocks);
   Fig. 1's table layout keeps long text readable.

### F15 — ResNet, Fig. 2 and Fig. 5 (He et al. 2016)  `figs/resnet_fig2.png`, `figs/resnet_fig5.png`  (residual archetype)

Depicts: x → [conv, relu, conv] with identity shortcut added by ⊕, then relu; Fig. 5 adds the bottleneck variant.

1. Blocks 193 × 46 px (h/w 0.24), white, **square corners**, 2-px (0.5 pt) black border; text "3×3, 64" cap 18 px
   (0.39 h) centred; no fills.
2. Gap between stacked blocks 46 px (**1.0 h**); the ⊕ sits 31 px below the last block; the output relu label 28 px
   below the ⊕.
3. Strokes 2 px (0.5 pt), small filled heads 10 × 8 px. **Residual = one smooth curve** that leaves the trunk at a
   plain T 28 px above the first block (20 px ≈ 2.3 Lh above the arrowhead base) and returns horizontally into the
   ⊕'s right side with a filled head; the curve stays ≈ 185 px to the right of the trunk at its widest.
4. — 5. ⊕ D = 32 px (**0.70 h**), stroke 2 px; cross 15–17 px = 0.56 of the inner diameter (thin, small).
6. Sans; block labels cap 18 px; "relu" to the right of the arrow, 40 px (2.2 t) from the trunk line and vertically
   centred in the gap; "64-d" right of the input line; "+ x" left of the ⊕ (Fig. 2); all black.
7. — 8. Two or three identical rectangles on one axis, one curve, one node — the minimal residual diagram.

### F16 — U-Net, Fig. 1 (Ronneberger et al. 2015)  `figs/unet_fig1.png`  (archetype for tensor-shape labels)

Depicts: encoder bars (left, descending), decoder bars (right, ascending), conv / max-pool / up-conv arrows between
bars, long gray "copy and crop" skip arrows across the U, channel counts and spatial sizes on every bar.

1. Feature maps are **thin vertical bars** (#719ece, 5 px wide, 14–347 px tall); multi-channel maps are drawn as
   2–5 adjacent bars or a dashed bar; no text inside.
2. Each level is offset ≈ 52 px right and ≈ 96 px down from the previous one; operation arrows are ≈ 30 px long;
   skip arrows span the whole width (≈ 700 px).
3. Operation arrows are thick (8–10 px) and short, colour-coded (blue #00007f conv 3×3, dark red #7f0000 max-pool,
   green #007f00 up-conv, teal #007f7f 1×1 conv) with filled heads; skip arrows are light gray (#b2b2b2), 8–10 px
   thick with wide flat heads; the legend lists them with text in the matching colour.
4. — 5. — 6. **Dimension labels are gray #7f7f7f, digit height 15 px (0.68 t), and live in the margin:** the channel
   count is centred **above** the top end of its bar (4 px clear), the spatial size ("572 × 572") is **rotated 90°
   counter-clockwise along the outer side** of the bar (3–4 px clear); nothing is written on a line or over a shape.
   Input/output labels are black (cap ≈ 22 px), three short lines, left-aligned at the ends.
7. Fan-out: one bar splits into 2–3 adjacent bars (channels) with one arrow per bar; skip arrows run from the encoder
   level horizontally to the decoder level.
8. A symmetric U-shaped composition with exactly repeating steps; bars encode tensors without text; a legend
   explains every arrow style; numbers are gray and small but always in free space.

### F17 — Swin Transformer, Fig. 3 (Liu et al. 2021)  `figs/swin_fig3.png`

Depicts: (a) Images → Patch Partition → Stage 1–4 (Linear Embedding / Patch Merging + Swin Transformer Block ×2/×6)
with tensor shapes above every stage; (b) two successive Swin blocks (LN, W-MSA/SW-MSA, ⊕, LN, MLP, ⊕).

1. Blocks: "Swin Transformer Block" 147–150 × 257 px (3-line label), "Patch Partition" / "Patch Merging" /
   "Linear Embedding" 50–52 × 257–261 (label rotated 90°), "Images" 88 × 95 (visual); white fill, **3–4 px (1 pt) black border**, r ≈ 12–14 px; right panel:
   LN 112 × 47 (green #d5e7d4), MLP 112 × 37 (blue #a8c3eb), W-MSA 108 × 46 (pink #cca2be), same border.
2. Horizontal gaps between elements: 35 px (Images → Patch Partition, Linear Embedding → block), 55 px (Patch
   Partition → Linear Embedding) and 66 px (block → next Patch Merging, crossing the container border with 16 px
   inner padding); the "×2" band below the block is 36 px high. Detail panel: MLP → LN 38 px and W-MSA → LN 38 px
   (arrow gaps, **0.8 h1**); LN → ⊕ 36 px, ⊕ → W-MSA 28 px, ⊕ → MLP 20 px (head-less stubs, 0.4–0.8 h1).
3. Arrows 3–4 px, filled heads 13–15 × 12 px; one horizontal axis for (a). **Residual (right panel):** lane 32 px
   from the block edge (**0.68 h1**) and 28 px from the container's dashed border; the tap is a plain T **on a
   head-less trunk segment** (24 px below the LN, 9 px above the ⊕ — no arrowhead anywhere near); re-entry arrow into the ⊕'s right side at
   mid-height, tip on the circle. Trunk segments into a ⊕ carry no arrowhead.
4. Stage containers: **dashed** rounded rectangles (r ≈ 40 px; dash 11 px, gap 11 px, stroke 3–4 px, i.e. dash = 3 s),
   no fill; the stage name sits inside at the top centre; **"×2" / "×6" sit centred below the block inside the
   container**, cap 18 px (0.75 t), regular, black.
5. ⊕ D ≈ 38 px (**0.8 h1**), stroke 2–3 px, white fill; **cross spans the full inner diameter** (tips touch the
   circle), stroke 2 px; node label z^l to the left of the circle, 20 px clear.
6. Serif (Computer Modern); block labels cap 24 px (6 pt in print ≈ 8.5 pt font); 3-line labels with pitch ≈ 46 px
   (1.9 t); **tensor-shape strings (H/4 × W/4 × 48) are black math, cap 24 px (fraction stack 39 px), centred above
   their stage container with 16 px (0.67 t) clearance from the dashed border.**
7. No fan-out in (a); the only branches are the two residual bypasses of the detail panel.
8. One axis for (a), one axis for (b); dashed borders separate grouping from processing blocks; shape strings always
   above, repeat counts always below — fixed slots for each kind of annotation.

### F18 — MAE, Fig. 1 (He et al. 2022)  `figs/mae_fig1.png`

Depicts: masked image → visible tokens (cyan) → encoder → full token sequence with gray mask tokens → decoder →
reconstructed patches (salmon).

1. Encoder 102 × 287 px and decoder ≈ 101 × 116 px: gray #d1d2d3 rounded blocks (r ≈ 14 px = 0.14 w), border #808285
   2–3 px, label centred (cap 18 px); tokens are 28 × 28 px squares stacked in columns (2–4 px gaps or flush).
2. Token columns 13–14 px from the encoder/decoder; arrows ≈ 35 px long; elements on one horizontal axis.
3. Gray arrows (#808080, 3 px) with **open** heads, all of the same length.
4. Omitted tokens shown as vertical "⋮" in the columns.
5. — 6. Sans, black; labels "input", "target" (cap 18 px, 1.9 % of the width) centred under the images.
7. Split: encoder output → full sequence with mask tokens inserted (no arrows, adjacency only).
8. Five colours (cyan #a4dcdf visible token, gray #a7a9ac mask token, salmon #ea7d73 output, block gray, arrow gray);
   one axis; nothing decorative.

### F19 — CLIP, Fig. 1 (Radford et al. 2021)  `figs/clip_fig1.png`

Depicts: two encoders (text, image), token and image embeddings, an n × m similarity matrix; (3) zero-shot use.

1. Encoders are **trapezoids** 144 × 235 px (lavender #e1d5e7 with purple border #9673a6; green #d5e7d4 with green
   border #82b366); token cells 69–73 px squares (lavender), image cells 70 × 69 (green) stacked flush; matrix cells
   69 × 69 white with 2-px gray (#999999) borders, diagonal cells blue #d9e7fb; label text inside the trapezoids
   centred on two lines (cap ≈ 22 px).
2. Cells share borders (0 gap); matrix to embeddings ≈ 20 px; the two towers sit at the two ends of the figure (≈ 1000 px apart) with the matrix
   between; "(3) Use for zero-shot prediction" separates the right part.
3. Arrows gray #4d4d4d, 2–3 px, **open** heads; a horizontal **bus** from the text encoder with four vertical drops
   (54 px) onto the centres of T1, T2, T3, TN; the image encoder output reaches every I_k through a vertical bus with
   rounded elbows and one arrow per cell.
4. — 5. — 6. Sans (Verdana-like), black, cap ≈ 22 px; cell labels (I₁·T₁) ≈ 18 px; the prompt template in a white
   box with a monospace font and the variable in violet.
7. Fan-out = bus + drops at the target centres with "⋯" for omitted targets; fan-in = bus + elbows with one head per
   target.
8. Three columns (text tower | matrix | image tower) with aligned rows; the matrix's diagonal highlight is the only
   data-encoded colour; a numbered section label in a larger bold font.

### F20 — FlowER (electron flow matching), Fig. 1c (Joung et al. 2025)  `figs/flower_fig1.png`

Depicts (panel c): bond-electron matrix + noise (⊕, z ~ N(0, σ)) → radial basis function → Transformer block × 6 ←
one-hot atom encoding and time-step embedding → two heads (lone-pair prediction, bond prediction); a "structure
transformation" loop returns the output to a ⊕ at the input.

1. The transformer is a big rounded gray panel (r ≈ 14 px) with two faint stacked copies behind it and a white
   rounded label box "Transformer block × 6" (soft shadow) centred inside; matrices are black-bordered squares
   (≈ 190 px) with pink highlighted cells; the two heads are black-bordered squares inside a dashed container.
2. Three inputs merge on the left of the transformer panel with ≈ 60–80 px spacing; heads stacked with ≈ 40 px gap.
3. Thin black arrows (2–3 px) with filled heads ≈ 14 px; the loop is a plain orthogonal line with rounded corners
   and its label centred below the horizontal run.
4. The repeat count is part of the block label ("Transformer block × 6") instead of a container.
5. ⊕ small (D ≈ 30 px) with a thin cross ≈ 0.6 of the inner diameter.
6. Sans, black, cap ≈ 20 px; every arrow/element has a one- or two-line label centred below or above it with
   ≥ 10 px clearance; row/column headers of the matrices outside the squares.
7. **Two parallel heads**: the trunk (right edge of the transformer panel) emits two horizontal arrows, each with its
   own head, into the two head squares stacked vertically; both heads share one dashed container.
8. A left-to-right main flow with inputs entering from the left/bottom and the loop running below everything; a
   single gray tone for the model, black for data.

### F21 — WLN/WLDN, Figs. 1–2 (Coley et al. 2019)  `figs/wln_fig1.jpg`, `figs/wln_fig2.jpg`

Depicts: Fig. 1: reactants → attributed graph → predicted bond changes → candidate products → ranked products;
Fig. 2: WLN details (iterative convolution, local features, global attention, pairwise scores).

1. Neural networks are tall thin rounded rectangles labelled "NN"; feature vectors are rows of small pastel circles
   (green/yellow/pink/purple/blue); molecules in ChemDraw style; panels A–E with bold short titles.
2. Panels on a 2-row grid with ≈ 30–40 px gutters; inside a panel the elements are tightly packed.
3. Flow between panels = **thick curved black arrows** (3–4 px); inside panels thin straight arrows; plain ⊕ / ⊗
   nodes (D ≈ 14 px) with thin symbols.
4. Repeat structure shown by "⋮" columns of feature vectors. 5. Small ⊕/⊗ nodes (0.5 × the "NN" width).
6. Bold italic math labels (f_u, f_uv, c_v) beside elements; small bold sans annotations ("new atom features",
   "attention score") next to their arrows; numbers (0.7, 0.4, 0.6) bold next to the lines; "Key" legend box at the
   bottom right.
7. Pairwise scores: two feature columns (c_a, c_b) merge through ⊗ and an NN into s_ab; global attention: three NN
   outputs combine through ⊗, + and an NN.
8. Clear macro-structure (lettered panels, curved flow arrows, legend) although the micro-level is dense; tensor
   slabs with axis labels written along the slab edges (Fig. 1C).

---

## 2. Synthesised drafting constraints (auto-checkable)

Notation: h1 = one-line block height, h = height of the block concerned, w = its width, s = arrow stroke,
Lh = arrowhead length, t = block-label cap height, ta = annotation cap height, D = ⊕ outer diameter. Every bound was
observed in the reference set; where the references disagree the tighter value that all legible figures satisfy is
used. "Check:" describes the automated test. Figures in brackets are the evidence.

### A. Grid and block geometry

**C1. One width per column.** All blocks stacked in one column have the same width (|Δw| ≤ 0.5 % w) and the same
centre x (|Δ| ≤ 1 px); a figure uses at most 3 distinct widths within any one column (a horizontal pipeline may
size each block to its label: F3-left, F2-left).
Check: cluster block rects by column; compare widths and centres. [F1: 14 blocks → 1 width (200 px); F3: 6 → 1 (192);
F13: 4 columns → 1; counter-example F2-left, widths 113–178 px]

**C2. Block size is derived from its label.** w ≥ text_w + 2·px with px ≥ 0.6·t; h = n·pitch + 2·py with
pitch ∈ [1.2, 1.9]·t and py ∈ [0.2, 0.8]·t; px, py and pitch are constant within a figure (|Δ| ≤ 1 px); one-line
h/w ∈ [0.15, 0.40]; w/h1 ∈ [2.4, 7].
Check: measure the rendered text (real font metrics), compare with the rect. [F1: py = 5 px = 0.23 t, pitch 37 px;
F3: py = 14.5 px = 0.76 t; F8: py = 14 px = 0.54 t, px = 15 px = 0.58 t; F15: py = 14 px = 0.78 t; F17: pitch 46 px]

**C3. Corner radius.** 2.5·s ≤ r ≤ 0.5·h and r ∈ [0.03, 0.20]·w; identical for all blocks of the same role; r = h/2
(pill) only for token / step elements.
Check: read the rx/ry of every rect. [F1 r ≈ 10 px = 0.05 w; F3 9–14 px; F18 14 px = 0.14 w; F13 pills; F15/F8 square
corners only with ≤ 0.75 pt borders]

**C4. Three gap classes only.** Between vertically stacked blocks: (i) *stub* (no arrowhead): 0.25–0.35·h of the shorter
block; (ii) *arrow gap*: 0.50–1.00·h of the shorter block; (iii) *flush* (shared border, gap ≤ 0.1·s) only for literal
repeats of the same block or for table cells. Within one class all gaps are equal (±5 %).
Check: classify each vertical neighbour pair and compare. [stub: F1 8–10 px / 32; F3 13 px / 48. arrow gap: F2 0.95 h,
F15 0.88–1.0 h, F3 0.75 h, F10 0.70 h, F8 0.68 h, F13 0.55 h. flush: F9 Interaction ×6, F19 cells, F5 cells]

**C5. A gap must hold its content.** An arrow gap satisfies g ≥ 1.6·Lh + s (so that at least 0.6·Lh of bare shaft is
visible). If a label stands beside the arrow inside the gap, or in a band between a block and its container border,
then g ≥ ta + 2·c with c ≥ max(0.4·ta, 2·s). Otherwise enlarge the gap (never shrink the label).
Check: for every arrow, label and container band compute the free space. [F8: 37 ≥ 20 + 2·8.5; F17 "×2" band
36 ≥ 18 + 2·9; F1 arrow gaps 40–49 px with Lh = 14; F3 34–39 px with Lh = 18–20]

**C6. Uniform connectors.** All connectors of one relationship class have the same length (±10 %) and the same number
of segments; main-flow arrows are collinear on the column axis (|Δx| ≤ 1 px) and orthogonal (0°/90°); the only
non-orthogonal connector allowed is a single smooth curve replacing the 3-segment route of a one-block residual.
Check: compare connector lengths per class; check segment directions. [F1, F3, F13, F18; curve: F15]

### B. Lines, arrows, junctions

**C7. Three stroke weights.** Border = (1.0–1.25)·s, node = (0.6–0.8)·s, no other weights; at final print size
0.5 pt ≤ s ≤ 1.5 pt.
Check: collect all stroke-widths. [F1 s = 4–5 px = 1.0–1.25 pt; F3 3 px = 0.75 pt; F17 3–4 px; TikZ figures 2 px = 0.5 pt]

**C8. Arrowhead.** Filled triangle, Lh = (3.0–5.0)·s, Wh = (0.7–1.3)·Lh (preferred 0.9–1.0), Lh ∈ [0.3, 0.5]·h1; the tip touches the target
border (overlap 0–1 px) and the head never overlaps the border from the inside. Open heads only if the entire figure
uses them; never mix filled and open heads.
Check: head polygons vs. stroke and targets. [F1 14 × 13 px; F8 13–16 × 12; F17 13–15 × 12; F15 10 × 8; open only: F7, F11, F18, F19]

**C9. Ports.** A single connector attaches at the midpoint of a block edge; k parallel connectors attach at the
fractions (2i−1)/(2k), i = 1…k, of that edge, symmetric about the centre (|Δ| ≤ 2 % w); no connector leaves a corner.
Check: attachment points vs. edge geometry. [F1/F3 fans at 22 / 50 / 78 %; F19 drops at the cell centres; F3 ten arrows / F16 nine arrows at constant pitch]

**C10. No shared paths — use lanes.** Two flows never overlap along a segment; parallel flows use separate lanes with a
pitch ≥ 3·s and ≥ 2.5·s clearance to any block edge.
Check: segment–segment intersection with stroke buffering. [F1: decoder residual lane + cross-attention lane 25 px
apart with 5-px strokes; F3: lane 15 px from the block, 31 px from the container]

**C11. Residual bypass.** Offset from the sub-layer block edge d = (0.5–0.7)·h1 (≥ 3·s), the same for all bypasses of
the figure (±5 %); clearance to the container border ≥ max(0.4·d, 3·s); the route has three segments (out, along, in)
with rounded corners rc ∈ [0.25, 0.7]·h1; it never crosses the trunk or another bypass.
Check: lane x (or y) vs. block edge and container; segment count; corner radii. [F1: d = 51 px = 1.6 h1 = 0.66 h_sub,
rc ≈ 20 px; F3: 15 px = 0.31 h1, rc ≈ 12 px; F17: 32 px = 0.68 h1; F9: 13 px = 0.28 h; the measured spread is
0.28–1.6 h1 — pick one value inside 0.5–0.7 h1 and keep it]

**C12. T-junction placement** (fixes defect b). A tap-off lies on a trunk segment at 25–75 % of that segment's free
length (preferred 35–65 %); its distance to the nearest arrowhead base is ≥ 1.5·Lh (and ≥ 0.35·h1); it is never
within 0.5·h1 of a block edge that an arrowhead points into and never closer than 0.2·h1 to a node circle. A tap is
never drawn at an arrowhead.
Check: for every junction, distances to the segment ends and to nearby heads. [F1: tap at 50 % of a 74-px
segment, 22 px = 1.6 Lh above the head base; F15: 20 px ≈ 2.3 Lh; F3: taps at the midpoints of head-less
segments; F17: tap 24 px below the LN and 9 px above the ⊕ on a head-less segment]

**C13. Headless stubs.** A trunk segment is drawn without an arrowhead if it carries a tap or if its free length is
< 1.6·Lh + s; the arrowhead reappears on the next segment that ends at a block.
Check: heads on segments with taps or short free length → error. [F1 sub-layer → Add & Norm (8–10 px); F3 ⊕ → MLP
(13 px) and Norm → ⊕; F17 LN → ⊕ and ⊕ → MLP]

**C14. Junction markers and the arrowhead exclusion zone.** A tap between lines of identical weight and colour is a
plain T — no dot (27 of 27 reference figures). A filled dot (diameter 2.5·s, same colour) is permitted only where
≥ 3 lines meet or where line styles differ (e.g. a dashed skip joining a solid trunk). No connector end point other
than its own target may lie within 1.5·Lh of any arrowhead (base or tip).
Check: end points vs. head polygons (buffered by 1.5·Lh); dot only under the stated conditions.

**C15. No crossings.** Zero crossings between connectors (among the pixel-measured figures only F1 has a single one;
F6, the least legible figure of the set, has several). If a crossing is truly unavoidable there is at most one, drawn as a plain crossing
or a hop of radius 2.5·s, never with a dot. Connectors never pass through text, through a block interior, or along a
block border.
Check: pairwise segment intersection; segment vs. rect interior (except a trunk passing through a node on its axis);
segment vs. expanded text boxes.

### C. Containers and the N× notation

**C16. N× label.** Same family and weight as block labels, cap height (0.9–1.1)·t, same colour; one placement style
per figure: (a) outside the container on the lane-free side, gap (0.6–1.0)·h1, vertically centred on the lower half
of the container [F1]; (b) inside the container's top-left corner, inset (0.3–0.4)·h1 from both borders [F3];
(c) centred in a band below the blocks inside the container [F17]. The label keeps ≥ 0.3·h1 from every block and
≥ 0.4·t from the container border.
Check: text style vs. block labels; distances.

**C17. Container padding.** p = (0.5–0.65)·h1 (≥ 3·s) on every side without a lane; on a lane side p = d + clearance
(C11); top and bottom equal (±10 %).
Check: container rect vs. content bbox per side. [F1 17–20 px = 0.55–0.6 h1 and 69–74 px on the lane side; F3 26–29 /
52 px; F17 16–26 / 60 px]

**C18. Container style and nesting.** Radius = 2–3 × block radius; border weight = block border weight; fill = neutral
light gray (F1 #f3f3f4, F3 #e4e4e4, F4 #efefef) or one flat tint (F8 #ffb37e / #ffeda8), or no fill with a dashed
outline (dash = 3·s, gap = 3·s). At most three nesting levels; inner padding and radius are ≥ 25 % smaller than the
outer ones. Container titles may be bold but ≤ 1.3·t, centred on the top edge inside (F6, F17) or at a fixed corner (F8).
Check: nesting depth, radii, dash pattern, title size.

### D. The ⊕ node

**C19. Size.** Outer diameter D = (0.8–1.2)·h1 and D ≥ 8 × its stroke; white fill.
Check: circle diameter vs. h1. [F1 32 px = 1.0 h1; F3 52 = 1.08; F8 48 = 0.89; F17 38 = 0.8; F15 32 = 0.70 is the
smallest and reads light]

**C20. Stroke.** w⊕ = (0.6–1.0)·s, never below 0.5 pt at print size.
Check: circle stroke vs. s. [F1 3 px vs. 4–5; F3 3 vs. 3; F17 2–3 vs. 3–4; F15 2 vs. 2]

**C21. The cross fills the circle** (fixes defect c). Total cross length = (0.82–0.95)·(D − 2·w⊕), i.e. the tips stop
0.5–1.0·w⊕ short of the inner edge; cross stroke = circle stroke (0.6–1.0·s, recommended 0.75·s); both arms equal
and centred (|Δ| ≤ 1 px).
Check: cross length vs. inner diameter; stroke equality.
Evidence: F17 = 1.00, F1 = 0.83 (both read well). Figures with a short cross — F3 0.43, F15 0.56, F8 0.57, F10 0.62,
F9 0.39 — rely on large circles and still read weakly at print size; do not copy them.

**C22. Position.** On the trunk axis; gap from the circle to any block ≥ 0.25·h1; the trunk enters at the bottom pole
and leaves at the top pole with no arrowhead inside; a bypass enters horizontally at the mid-height of a side with its
tip on the circle (C8); node labels (z^l) stay ≥ 0.4·t outside the circle.
Check: circle centre vs. trunk x; distances. [F3 13–15 px = 0.27–0.31 h1; F17 label 20 px clear]

### E. Text and annotations

**C23. One type scale.** One sans family for all labels (math symbols in a matching math font). Block-label cap height
t = (1.2–2.4) % of the figure width; annotation cap height ta = (0.7–0.85)·t; titles (container / panel) may be bold
but ≤ 1.3·t; the ratio largest/smallest text (panel letters exempt) ≤ 1.6; multi-line pitch 1.2–1.9·t. At the final
printed width P (inches) and SVG viewBox width W the font sizes must satisfy label ≥ 6·W/(72·P) (preferred 7)
and annotation ≥ 5·W/(72·P) (preferred 6) user units.
Check: font sizes vs. viewBox and declared print width. [print sizes: F1 ≈ 7.6 pt, F3 ≈ 6.6 pt, F8 ≈ 8.3 pt,
F17 ≈ 8.5 pt labels; F12 ≈ 5.2 pt and F6's 4.5-pt annotation sit at or below the hard limit]

**C24. Colour.** Block labels, container titles and arrow names: black (#000–#222). Dimension / shape labels: gray
#7f7f7f–#8c8c8c, only on white or on fills with relative luminance ≥ 0.60 (contrast ≥ 3.5 : 1); black on darker fills. Gray on a tinted panel (F8: #8a8a8a on #ffb37e) drops to ≈ 2 : 1 contrast — use a darker gray
(#595959) or black on tints.
Check: text fill colours and the luminance under the text bbox. [F16 #7f7f7f; F8 ≈ #8a8a8a; F9 #898989; F1/F3/F17 use black]

**C25. Where annotations go** (fixes defect a), in this order of preference: (i) beside the arrow, inside the
inter-block gap, offset ≥ 0.45·ta from the line edge, vertically centred on the free part of the segment and ≥ c from
both blocks (C5) [F8: 8–14 px]; (ii) in the outer margin — above the element and horizontally centred, ≥ 0.25·ta clear
[F16: 4 px; F17: 16 px = 0.67 t] — or rotated 90° counter-clockwise along the outer side of a tall thin element with
≥ 0.2·ta clearance [F16: 3–4 px]; (iii) straddling a horizontal arrow: first line above, second line below, each
≥ 0.35·t from the line [F12: 5–7 px]. Never centred on a line, never inside a block, never between a block and the
arrowhead that points into it.
Check: classify each annotation's position relative to the nearest line / block and apply the stated clearance.

**C26. Clearance audit** (fixes defect a). Expand every text bounding box by m = max(0.25·cap height, s). The expanded
box must not intersect any block or container rectangle (border included), any connector stroked with width s, any
arrowhead polygon, any node circle, or another expanded text box. Any intersection is a hard error.
Check: rectangle–rectangle and rectangle–buffered-polyline intersection tests on the rendered geometry (font metrics
measured, not estimated). Reference minimum clearances: 3–5 px (F16, F12), 8–16 px (F8, F17, F1).

**C27. Text inside blocks.** Centred horizontally and vertically; text width ≤ w − 2·(0.6·t); text height ≤ h − 2·(0.2·t);
at most three lines; no dimension text inside blocks (the only in-block numbers are kernel / channel descriptors that
are the block's own name: F15 "3×3, 64", F8 "W ● +b").
Check: text bbox vs. rect with the padding rule.

### F. Fan-out, fan-in, parallel heads

**C28. Split and merge.** A split is: trunk → straight bus bar (length = span of the target ports) → k equal arrows to
the ports of C9; at most four arrows are drawn explicitly, the rest are replaced by "⋯" centred in the remaining span.
A merge is the mirror image without arrowheads at the junction. Bus-to-block distance ≥ 1.5·Lh + s.
Check: bus geometry, number of explicit arrows, head placement. [F1/F3: 3 arrows at 22 / 50 / 78 %; F19: 4 drops at
cell centres + "⋯"; F2: 3 arrows at 1/6, 1/2, 5/6]

**C29. Parallel heads.** k output heads of one trunk have equal widths, sit side by side (or stacked) with gaps
(0.6–1.0)·h1, each is fed by its own connector that leaves the trunk at a C12 tap and ends with its own arrowhead;
left-to-right (top-to-bottom) order = order in the caption; each head carries a title of size t. "h parallel copies"
inside one block are denoted by two gray outline copies offset (0.05–0.06)·w up and to the right behind the block.
Check: head sizes / gaps / order; arrow per head. [F20: two stacked heads in one dashed container; F19: two towers;
F2/F10: stacked copies]

### G. Whole figure

**C30. Palette, alignment, legend, print size.** At most 5 fills + 1 neutral gray + white background; pastel fills
(L* 85–92) with either black borders (weight ≥ s) or darker same-hue borders; one colour per semantic role used
consistently. Block edges snap to ≤ 4 x-coordinates per column; side-by-side panels align on their top edges with a
gap ≥ 0.75·h1 (separator optional); outer margin ≥ 0.5·h1. If more than one arrow style or colour is used, add a
one-column legend in an empty corner with text of size ta (F16, F6). Final print-size check: s ≥ 0.5 pt, block-label
font ≥ 6 pt (preferred 7 pt), annotation font ≥ 5 pt (preferred 6 pt) — otherwise enlarge the figure or split it.
Check: colour count; histogram of rect edges; panel alignment; font sizes vs. print width.

### Starter parameter set (all values inside the measured ranges; h1 = one-line block height)

| quantity | value | evidence |
|---|---|---|
| label cap height t | 0.50–0.60·h1 | F1 0.69, F3 0.40, F8 0.48, F17 0.51, F15 0.39 |
| block width w | 3–5·h1 (≥ text_w + 1.2·t) | F1 6.4, F3 4.1, F8 2.7, F15 4.2, F10 4.8 |
| block corner radius r | 0.06·w (≥ 2.5·s) | F1 0.05, F3 0.05–0.07, F18 0.14 |
| arrow stroke s | 0.08·h1, clamped to 0.5–1.25 pt at print size | F1 0.16, F3 0.06, F8 0.06, F17 0.09 |
| arrowhead | Lh = 3.5·s, Wh = Lh | F1 14 × 13, F17 13–15 × 12 |
| stub gap (no head) | 0.30·h | F1 0.28, F3 0.27 |
| arrow gap | 0.75·h of the shorter block (≥ 1.6·Lh + s; ≥ ta + 2c with a label) | F3 0.75, F10 0.70, F8 0.68, F15 1.0 |
| bypass offset d | 0.6·h1 (≥ 3·s), one value per figure | F1 1.6, F3 0.31, F17 0.68 |
| bypass corner radius rc | 0.5·h1 | F1 0.6, F3 0.25 |
| container padding p | 0.6·h1 (lane side: d + 0.6·h1) | F1 0.55–0.6, F3 0.55, F17 0.35–0.55 |
| container radius | 2.5 × block radius | F1 2.2, F6 2.5 |
| dashed outline | dash 3·s, gap 3·s | F17 11 / 11 px |
| N× label | size t, regular; 0.8·h1 outside the container (or inset 0.35·h1 inside) | F1, F3 |
| ⊕ | D = 1.0·h1, stroke 0.75·s, cross 0.90·(D − 2·stroke), cross stroke = circle stroke | F1, F17 |
| annotation | cap 0.78·t, #808080, 0.5·ta from the line, 0.4·ta from blocks | F8, F16 |
| tap-off | mid-segment, ≥ max(1.5·Lh, 0.35·h1) from any head, on a head-less segment | F1, F3, F17 |

---

## 3. How the constraints answer the four reported defects

| defect | constraints | what the references do |
|---|---|---|
| (a) gray dimension labels buried under boxes | C5, C23, C24, C25, C26, C27 | PaiNN puts the number beside the arrow inside a gap that is sized for it (gap 37 px ≥ label 20 px + 2 × 8.5 px); U-Net puts numbers in the outer margin (above bars / rotated along the outer side); Swin puts shape strings above the container; Graph2SMILES straddles the line with 5–7 px clearance. In no reference does a label touch a line or a rect. |
| (b) horizontal line ending at the arrowhead of a vertical arrow | C8, C12, C13, C14 (C15) | Transformer: T on the shaft 22 px (1.6 Lh) below the head base, at mid-gap; ResNet: 20 px (≈ 2.3 Lh); ViT and Swin: taps only on segments without arrowheads. No reference ends a line at an arrowhead; none uses junction dots. |
| (c) ⊕ plus does not fill its circle | C19, C20, C21, C22 | Best legible nodes: Swin (cross = full inner diameter) and Transformer (0.83), circle D ≈ 1.0 h1, circle stroke ≈ 0.6–1.0 s, cross stroke = circle stroke. |
| (d) crowded, untidy | C1–C6, C7–C10, C15–C18, C23, C28–C30 | one width per column, ≤ 3 gap classes, three stroke weights, one corner radius family, ≤ 5 fills + gray, fixed slots for each annotation type, zero crossings, ≥ 6–7 pt labels. The busiest reference (LDM) violates exactly these: 4.5-pt annotation, mixed line styles, several crossings. |

## 4. Caveats

* Measurements come from rasterised PDFs at 288 dpi (± 1 px ≈ 0.25 pt); JPEG sources (F21) were only inspected visually.
* Ratios depend on the chosen h1; figures with very tall blocks (F17) or pills (F13) were normalised to their LN /
  Embedding block.
* Two figures are low-resolution rasters in arXiv (F2, F10 partially); their head sizes are visual estimates.
* The reference set is dominated by two traditions (draw.io/Keynote pastel block diagrams and TikZ line diagrams);
  the starter parameter set targets the pastel block tradition, which is what the prototype imitates.
