# I Was Just Cleaning Up

[![Caught Red-Handed: The Guilty Cat](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![Rank](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/Hasanrdp/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/rank.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![Reward](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/Hasanrdp/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/reward.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)

An entry for the make.fun bounty
[Caught Red-Handed: The Guilty Cat](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d).

The suspect: one orange tabby, frozen mid-lick. The evidence: a tipped
teal mug, a coffee lake across the table, paw prints marching through
the spill, coffee on both feet, a coffee moustache, and one raised paw
being very thoroughly cleaned. His statement, in full: "I WAS JUST
CLEANING UP."

## How it works

`main.py` draws the whole scene from scratch with the Python standard
library only — a small scanline rasterizer (ellipses, polygons, stamped
strokes), a hand-built stroke font for the speech bubble, 2x
supersampling for smooth edges, and a hand-rolled PNG encoder. No
image libraries, no assets, no network.

The render is deterministic: every run writes the same 1024x1024 PNG
(56,197 bytes), and the program verifies the output against a pinned
byte count and SHA-256 before writing it to `/output/entry.png`.

## Run it

```sh
python3 -P -s main.py
```
