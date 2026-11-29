---
title: Built-in Sets & Environments
description: Explore all 7 ready-made sets in PraisonAI Film — indoor rooms, outdoor neighborhoods, automatic cutaway walls, and custom sets.
---

# Built-in Sets & Environments

Pick a complete, pre-furnished world with a single line in `film.yaml`. You never have to build backgrounds by hand.

## Quick Example

```yaml
set: cafe
```

## All 7 Ready-Made Sets

| Set Name | Environment | Key Props Included | Best For |
|---|---|---|---|
| **`garden`** | Sunny front yard | House, front door, mailbox, stepping stones, bush, tree | Starter films, greetings, home explainers |
| **`park`** | Open green park | Pond, trees, bench, picnic table, bushes | Outdoor conversations, pets, casual stories |
| **`street_corner`** | City pavement & crossing | Bakery shop front, road, zebra crossing, traffic light, bench, car, lamp post | Meetings, city demos, deliveries |
| **`cafe`** | Cozy coffee shop interior | Counter, tables, chairs, mugs, window, warm lighting | Interviews, two-person discussions |
| **`kitchen`** | Home kitchen | Counter, stove, kettle, fridge, table, chairs | Everyday routines, product demos |
| **`living_room`** | Home lounge | Sofa, rug, lamp, TV, shelf, window | Relaxed explainers, storytelling |
| **`office`** | Modern workspace | Desks, office chairs, laptops, monitors, whiteboard | Tech explainers, SaaS demos, studio briefs |

---

## Automatic Cutaway Walls

Indoor sets (`cafe`, `kitchen`, `living_room`, `office`) automatically hide whichever wall sits between the active camera and your cast. When the camera orbits or cuts to a reverse angle, the walls swap cleanly so faces and action are never blocked.

## Customizing a Built-In Set

Extend any built-in set with `from:` to change its size or add extra props:

```yaml
set:
  from: park
  props:
    - {id: sign_bench, type: bench, at: [60, 20], h: 90}
```

Or define a completely custom ground and bounds:

```yaml
set:
  ground: grass
  bounds: [-120, -120, 120, 120]
  base: 0
  props:
    - {id: main_desk, type: desk, at: [0, 0]}
```

## Next Step

Customize furniture, tech gear, and outdoor details in **[Modular Props & Placement](props.md)**.
