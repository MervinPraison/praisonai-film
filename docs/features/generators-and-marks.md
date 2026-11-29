---
title: Generated Sets, Auto-Dressing & Stage Marks
description: Visual example of capacity-checked stage marks (mark.A), procedural set generators, and automatic prop dressing.
---

# Generated Sets, Auto-Dressing & Stage Marks

For larger or repeatable scenes, PraisonAI Film includes **named stage marks (`marks:`)**, **procedural set generators**, and **automatic prop dressing**.

---

## 1. Stage Marks (`marks:`) — Visual Example

Define named spots once inside `set.marks`, then direct characters cleanly with `mark.<name>` — `at: mark.host_spot` places them standing in front of the bench, and `sit, on: mark.host_spot` automatically sits them on `sit: bench.seat_l`:

![Mira seated cleanly on mark.host_spot while Sam waves from mark.guest_spot](../images/showcase/marks-demo.jpg)

Exact YAML that produced the frame above:

```yaml
set:
  from: park
  marks:
    host_spot: {at: bench.front, sit: bench.seat_l, capacity: 1}
    guest_spot: {at: [105, 110], capacity: 1}

cast:
  mira: {from: mira, at: mark.host_spot}
  sam:  {from: sam, at: mark.guest_spot, facing: mira}

action:
  - {who: mira, do: sit, on: mark.host_spot, at: 0.1}
  - {who: sam, do: wave, at: 0.3, dur: 1.2}

cameras:
  view: {preset: two_shot, who: [mira, sam]}
edits:
  cut: [[0, view]]
```

- **Capacity protection:** PraisonAI Film verifies the whole timeline and flags an error if more actors occupy a mark at once than its `capacity:` allows.
- **Built-in marks on every library set:** Every ready-made set (`garden`, `park`, `street_corner`, `cafe`, `kitchen`, `living_room`, `office`) already defines `mark.A`, `mark.B`, and more so you can drop characters in immediately without guessing coordinates!

---

## 2. Procedural Set Generators & Automatic Dressing

- **Procedural generators (`src/generators/`):** Generate fresh `kitchen`, `park`, and `street` layouts from parameters.
- **Automatic dressing (`src/dress/`):** Adds lived-in details automatically (`counter_clutter`, `fence_bushes`, `rug_under`, `street_furniture`).
