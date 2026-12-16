# Exhibit A: I Was Never Here — 1 Golden, 1 Exploded Sofa, 5 Evidence Markers

[![make.fun · u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![rank](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/didinska21/exhibit-a-sofa-scene-1216/rank.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![reward](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/didinska21/exhibit-a-sofa-scene-1216/reward.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)

A crime scene, allegedly. A golden retriever sits proudly in the middle of an
exploded sofa cushion, fluff on its head, paw raised in dismissal, five
evidence markers in the stuffing — insisting, in writing, that it was never
here.

## How it works

`main.py` renders the whole picture with the Python standard library only —
no Pillow, no network. A small scanline rasterizer (ellipses, polygons,
capsule strokes, a hand-drawn stroke font) draws the scene at 2x
supersampling, box-downsamples to 1024x1024, and encodes the PNG by hand
(`zlib` + CRC chunks). The fluff scatter uses a seeded LCG, so every run
produces byte-identical output at `/output/entry.png`.

## Scene anatomy

- The suspect: big golden retriever, chest out, half-lidded side-eye, smug
  asymmetric grin, one paw raised in dismissal, fluff on its head and nose.
- The victim: red sofa with two jagged cushion tears, springs popping out,
  torn fabric flaps, stuffing bursting and airborne.
- The evidence: five numbered markers, paw prints leading away, an
  "EXHIBIT A" tag, and DO NOT CROSS tape across the bottom.
- The alibi: a speech bubble reading "I WAS NEVER HERE."

## Run

```sh
python3 -P -s main.py   # writes /output/entry.png (1024x1024)
```
