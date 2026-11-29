---
title: Modular Props & Placement
description: Before-and-after visual guide to all 39 built-in props, atop placement, prop overrides, and named anchor spots.
---

# Modular Props & Placement

Every built-in set comes furnished, and you can add new props — or place objects directly on top of furniture with **`atop:`** — under `props:` in `film.yaml`.

## Before vs After Adding `props:` & `atop:`

| Before (Default `set: garden`) | After Adding `desk`, `laptop`, `mug` (`atop:`) & `bench` |
| :---: | :---: |
| ![Default garden without extra props](../images/showcase/props-before.jpg) | ![Garden after adding desk, laptop, mug atop desk, and bench](../images/showcase/props-after.jpg) |

Exact YAML that produced the **After** frame above:

```yaml
set: garden
cast:
  mira: {from: mira, at: [100, 90], h: 45}
props:
  - {id: demo_desk, type: desk, at: [135, 115], h: 180}
  - {id: demo_laptop, type: laptop, atop: demo_desk}
  - {id: demo_mug, type: mug, atop: demo_desk}
  - {id: demo_bench, type: bench, at: [135, 70], h: 180}
```

---

## Modifying an Existing Prop in a Set

Reuse the **same `id`** as a prop already inside the set (omitting `type:`) to move or tweak it without duplicating it:

```yaml
set: garden
props:
  - {id: box, at: [140, 60]}
```

## Complete Built-In Prop Catalog (39 Props)

- **Architecture & Streets:** `house` · `room` · `shop_front` · `window` · `fence` · `pavement` · `road` · `zebra_crossing` · `traffic_light` · `bus_stop` · `lamp_post` · `mailbox` · `stepping_stones`
- **Nature & Outdoors:** `tree` · `bush` · `flower_bed` · `pond` · `rock` · `swing` · `bin`
- **Furniture:** `bench` · `picnic_table` · `table` · `chair` · `office_chair` · `desk` · `counter` · `sofa` · `bed` · `shelf` · `rug`
- **Tech & Everyday Objects:** `laptop` · `monitor` · `tv` · `whiteboard` · `lamp` · `kettle` · `stove` · `fridge` · `mug` · `car`

## Named Anchor Spots

Reference spots naturally instead of guessing coordinates: `bench.front`, `box.front`, `counter.top`, `chair1.seat`, or `lights.signal` (switched between `red`, `amber`, and `green` with `do: set`).
