---
title: Sets, Environments & Props
description: Choose from 7 ready-made sets and 39 modular props, or customize any location in your film.yaml.
---

# Sets, Environments & Props

You never have to build a world from scratch. Pick one of the **7 ready-made sets**, then add or tweak any of the **39 built-in props** right inside `film.yaml`.

---

## All 7 Built-In Sets

Pick any location with a single line — `set: <name>`:

| Set Name | Location Vibe | Typical Uses |
|---|---|---|
| **`garden`** | Front yard with house, door, mailbox, stepping stones, bush, and tree | Greeting videos, starter films, home stories |
| **`park`** | Green park with pond, trees, bench, and picnic area | Outdoor conversations, pets, casual explainers |
| **`street_corner`** | City pavement with bakery shop front, road, zebra crossing, traffic light, and bench | Meetings, deliveries, city stories |
| **`cafe`** | Cozy interior with counter, tables, chairs, mugs, and warm lighting | Two-person discussions, interviews |
| **`kitchen`** | Home kitchen with counter, stove, kettle, fridge, table, and chairs | Everyday demos, cozy routines |
| **`living_room`** | Indoor lounge with sofa, rug, lamp, TV, shelf, and window | Relaxed explainers, home scenes |
| **`office`** | Workspace with desks, office chairs, laptops, monitors, and whiteboard | Product explainers, developer stories, studio briefs |

---

## Adding or Editing Props

Every set comes furnished, and you can add new props or move/change existing ones under top-level `props:`:

```yaml
set: park
props:
  # Add a new bench at world coordinates [x, y]
  - {id: extra_bench, type: bench, at: [80, 40], h: 180}

  # Place a mug directly on top of another prop
  - {id: coffee, type: mug, atop: picnic_table}
```

### Complete Built-In Prop Catalog (39 Props)

- **Architecture & Outdoors:** `house`, `room`, `shop_front`, `window`, `fence`, `pavement`, `road`, `zebra_crossing`, `traffic_light`, `bus_stop`, `lamp_post`, `mailbox`, `stepping_stones`, `pond`, `tree`, `bush`, `flower_bed`, `rock`, `swing`, `bin`
- **Furniture:** `bench`, `picnic_table`, `table`, `chair`, `office_chair`, `desk`, `counter`, `sofa`, `bed`, `shelf`, `rug`
- **Tech & Everyday Objects:** `laptop`, `monitor`, `tv`, `whiteboard`, `lamp`, `kettle`, `stove`, `fridge`, `mug`, `car`

---

## Smart Pathfinding & Cutaway Walls

You do not need to manually keyframe characters around furniture:

- **Automatic routing:** When a character walks (`do: walk`) or runs (`do: run`), PraisonAI Film automatically routes them cleanly around props, other characters, and roads (even waiting for green traffic lights at zebra crossings!).
- **Cutaway walls:** Indoor sets (`kitchen`, `cafe`, `living_room`, `office`) automatically hide walls that would block the active camera so faces and action stay clearly visible.
- **Named anchor points:** Reference spots naturally like `bench.front`, `mailbox.front`, or `counter.top` instead of guessing coordinates.
