---
title: Built-in Sets & Environments
description: Visual showcase of all 7 ready-made sets in PraisonAI Film — indoor rooms, outdoor neighborhoods, automatic cutaway walls, and custom sets.
---

# Built-in Sets & Environments

Pick a complete, pre-furnished world with a single line in `film.yaml`:

```yaml
set: cafe    # garden | park | street_corner | cafe | kitchen | living_room | office
```

## Visual Gallery — Every Built-In Set (`set: <name>`)

Change `set:` to any of these 7 names and your entire world switches immediately:

| `set: garden` | `set: park` |
| :---: | :---: |
| ![set: garden](../images/showcase/set-garden.jpg) | ![set: park](../images/showcase/set-park.jpg) |
| **`set: street_corner`** | **`set: cafe`** |
| ![set: street_corner](../images/showcase/set-street-corner.jpg) | ![set: cafe](../images/showcase/set-cafe.jpg) |
| **`set: kitchen`** | **`set: living_room`** |
| ![set: kitchen](../images/showcase/set-kitchen.jpg) | ![set: living_room](../images/showcase/set-living-room.jpg) |

### `set: office`

![set: office](../images/showcase/set-office.jpg)

---

## Automatic Cutaway Walls

Indoor sets (`cafe`, `kitchen`, `living_room`, `office`) automatically cut away whichever walls sit between the active camera and your cast (notice the front cutaway walls in the `cafe`, `kitchen`, `living_room`, and `office` renders above). When the camera turns or cuts to a reverse angle, the walls swap cleanly so faces and action stay visible.

## Extending or Creating a Custom Set

Extend any built-in set with `from:` to add props or marks, or build a custom ground and bounds:

```yaml
set:
  ground: grass
  bounds: [0, 0, 220, 140]
  base: 3
  props:
    - {id: main_desk, type: desk, at: [100, 70]}
```

## Next Step

See what happens when you add and stack props in **[Modular Props & Placement](props.md)**.
