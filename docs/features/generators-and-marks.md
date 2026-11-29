---
title: Generated Sets, Auto-Dressing & Stage Marks
description: Build procedural kitchen, park, and street sets, auto-dress scenes with clutter and greenery, and direct actors with capacity-checked stage marks.
---

# Generated Sets, Auto-Dressing & Stage Marks

For larger or repeatable productions, PraisonAI Film includes **procedural set generators**, **automatic prop dressing**, and **named stage marks** so scenes stay clean and collision-free.

---

## 1. Stage Marks (`marks:`)

Define named spots once inside your set (`marks:`), then direct characters using `mark.<name>` instead of repeating `[x, y]` coordinates:

```yaml
set:
  from: park
  marks:
    host_spot: {at: bench.front, sit: bench.seat_l, capacity: 1, note: "left seat by the pond"}
    guest_spot: {at: [40, 20], capacity: 1}

cast:
  mira: {from: mira, at: mark.host_spot}

action:
  - {who: mira, do: sit, on: mark.host_spot, at: 0.5}
```

- **Smart resolution:** `walk to: mark.host_spot` uses `at:`; `sit on: mark.host_spot` automatically uses `sit:`.
- **Capacity safety:** PraisonAI Film checks every mark over the entire timeline and flags an error if more actors occupy a mark at the same time than its `capacity:` allows.

---

## 2. Procedural Set Generators

In addition to the 7 static library sets, PraisonAI Film includes procedural generators for **`kitchen`**, **`park`**, and **`street`** layouts (powered by `src/generators/`) that arrange walls, fixtures, paths, and furniture from seed parameters.

---

## 3. Automatic Scene Dressing

Built-in dressing helpers (`src/dress/`) add realistic lived-in detail automatically without cluttering your YAML:

- **`counter_clutter`** — mugs and kitchenware spaced cleanly on counters
- **`fence_bushes`** — greenery aligned along fences and yard borders
- **`rug_under`** — rugs centered cleanly beneath living-room seating
- **`street_furniture`** — lamps, bins, and pavement furnishings along roads
