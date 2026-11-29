---
title: Actions, Timing & Obstacle Routing
description: Animated visual guide to all 26 plain-English actions, relative timing (at/after/with/delay), and automatic obstacle routing.
---

# Actions, Timing & Obstacle Routing

Tell characters what to do step by step under `action:`. PraisonAI Film automatically computes walking paths around props, turns characters smoothly, drives limb cycles, and chains steps cleanly.

## Live Animated Example (`walk` → `wave` → `jump`)

![Animated sequence showing walk, wave, and jump chained with after](../images/showcase/gif-actions.gif)

Exact YAML that produced the animation above:

```yaml
action:
  - {id: w, who: mira, do: walk, to: [125, 85], at: 0}
  - {who: mira, do: wave, after: w, dur: 0.9}
  - {who: mira, do: jump, after: prev, dur: 0.7}
```

---

## All 26 Built-In Actions

| Group | Actions | Example Step |
|---|---|---|
| **Locomotion** | `walk`, `run`, `wander`, `follow`, `jump`, `fly`, `drive`, `enter`, `exit` | `{who: mira, do: walk, to: bench.front}` |
| **Posture & Gaze** | `sit`, `stand`, `turn`, `face`, `look`, `wait` | `{who: sam, do: sit, on: bench}` |
| **Speech & Gesture** | `say`, `wave`, `nod`, `point` | `{who: mira, do: wave, dur: 1.2}` |
| **Props & Objects** | `reach`, `take`, `put`, `give`, `open`, `close`, `set` | `{who: mira, do: open, what: box.door}` |
| **Custom Keyframes** | `keys` | Fine-grained custom pose animation |

---

## Simple Relative Timing (`at`, `after`, `with`, `delay`)

| Timing Key | What Happens |
|---|---|
| **`at: 0`** | Starts at an exact timestamp in seconds |
| **`after: prev`** | Starts the instant the previous step finishes |
| **`after: <id>`** | Starts when the step with `id: <id>` finishes |
| **`with: <id>`** | Starts simultaneously with another step |
| **`delay: 0.4`** | Adds a pause (seconds) before starting |
| **`dur: 1.2`** | Overrides the duration of the step |

## Automatic Obstacle & Street Routing

- **Routes around furniture & people:** `walk` and `run` avoid solid props and yield briefly when two actors' paths cross.
- **Zebra crossings & traffic lights:** On `street_corner`, characters cross at the zebra crossing and pause at the curb until the traffic light is green.
