---
title: Modular Props & Placement
description: Use all 39 built-in props, place items atop furniture, override set props by ID, and reference named anchor spots.
---

# Modular Props & Placement

Every built-in set comes ready to film, and you can add new props — or reposition/modify existing set props — under `props:` in `film.yaml`.

---

## Adding New Props

Give each prop an `id`, a `type`, and a position (`at: [x, y]` or `atop: <other_prop>`):

```yaml
set: office
props:
  - {id: extra_desk, type: desk, at: [90, 20], h: 180}
  - {id: host_laptop, type: laptop, atop: extra_desk}
  - {id: coffee_mug, type: mug, atop: extra_desk}
```

## Modifying a Set's Existing Prop

Write a prop entry with the **same `id`** as a prop already in the set (leaving out `type:`) to adjust it without duplicating it:

```yaml
set: garden
props:
  - {id: mailbox, at: [140, 60]}
```

---

## Complete Built-In Prop Catalog (39 Props)

### Architecture & Streets
`house` · `room` · `shop_front` · `window` · `fence` · `pavement` · `road` · `zebra_crossing` · `traffic_light` · `bus_stop` · `lamp_post` · `mailbox` · `stepping_stones`

### Nature & Outdoors
`tree` · `bush` · `flower_bed` · `pond` · `rock` · `swing` · `bin`

### Furniture
`bench` · `picnic_table` · `table` · `chair` · `office_chair` · `desk` · `counter` · `sofa` · `bed` · `shelf` · `rug`

### Tech & Everyday Objects
`laptop` · `monitor` · `tv` · `whiteboard` · `lamp` · `kettle` · `stove` · `fridge` · `mug` · `car`

---

## Named Anchor Spots

Props expose intuitive anchor points so actions read like plain English:

- `bench.front` — stand in front of the bench
- `mailbox.front` — walk up to the mailbox
- `counter.top` — place a mug or kettle on the counter
- `traffic_light.signal` — switch a traffic light between `red`, `amber`, and `green` with `do: set`

Characters automatically walk **around** solid props and stop cleanly without clipping into furniture.
