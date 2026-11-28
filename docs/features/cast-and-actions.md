---
title: Cast, Characters & Actions
description: Use 11 ready-made characters, 6 body kinds, outfits, natural idle life, speech bubbles, and all 26 actions.
---

# Cast, Characters & Actions

Populate your film in seconds using ready-made characters or custom casts, then direct them using plain-English actions.

---

## 1. Ready-Made Characters (11 Library Cast Members)

Add any library character with `from: <name>`:

```yaml
cast:
  mira: {from: mira, at: [100, 80]}
  rex:  {from: rex,  at: [70, 80], facing: mira}
```

Available library characters:

- **People:** `ada`, `leo`, `mira`, `nana-rose`, `priya`, `sam`
- **Animals:** `marmalade` (cat), `pip` (bird), `rex` (dog), `rusty` (dog/animal)
- **Robot:** `bolt` (robot)

## 2. Create Custom Characters (6 Body Kinds)

You can also invent brand-new characters by picking a `kind`, optional `seed`, `outfit`, `palette`, `species`, or character `style`:

```yaml
cast:
  host:
    kind: human
    name: "Alex"
    at: [0, 0]
    outfit: office
    seed: 42
```

- **6 Body Kinds:** `human`, `dog`, `quad`, `cat`, `bird`, `robot` *(all 6 have dedicated sculpted renderers in `realistic` style as well as full support across all 5 illustrated styles!)*
- **Built-in Outfits:** `backpacker`, `office`, `rainy-day`, `winter-coat`
- **Built-in Palettes:** `dusk`, `house`, `monk`, `winter`
- **Built-in Species Presets:** `fox`, `rabbit`
- **Body Proportions:** `chibi`, `lanky`, `realistic`

## 3. Natural Life, Speech Bubbles & Captions

Characters feel alive automatically without extra animation lines:

- **`life:`** enables automatic blinking, gentle breathing, and facial moods (on by default; customize per character or set `life: false`).
- **Speech bubbles:** Any `do: say` step renders an automatically placed speech bubble that avoids covering faces.
- **Captions:** Add `captions: true` at the top of `film.yaml` to show spoken lines as bottom captions too (or `bubbles: false` to show captions only).

---

## 4. All 26 Built-In Actions

Write actions in sequence under `action:`:

| Category | Actions | Examples |
|---|---|---|
| **Movement** | `walk`, `run`, `wander`, `follow`, `jump`, `fly`, `drive`, `enter`, `exit` | `{who: mira, do: walk, to: bench.front}` |
| **Posture & Facing** | `sit`, `stand`, `turn`, `face`, `look`, `wait` | `{who: sam, do: sit, on: bench}` |
| **Communication** | `say`, `wave`, `nod`, `point` | `{who: mira, do: say, text: "Welcome!"}` |
| **Objects & Props** | `reach`, `take`, `put`, `give`, `open`, `close`, `set` | `{who: mira, do: open, what: mailbox.door}` |
| **Custom Keyframes** | `keys` | Fine-grained custom pose keyframing |

## 5. Easy Timing (`at`, `after`, `with`, `delay`)

You rarely need to calculate timestamps by hand:

- **`at: 0`** — Start at an exact second.
- **`after: prev`** — Start right when the previous step finishes.
- **`after: step_id`** — Start after a named step (`id: greet`) finishes.
- **`with: prev`** — Happen at the same time as the previous step.
- **`delay: 0.4`** — Add a short pause before starting.

```yaml
action:
  - {id: arrive, who: mira, do: walk, to: bench.front, at: 0}
  - {who: mira, do: wave, with: arrive, delay: 0.5, dur: 1.0}
  - {who: mira, do: say, after: arrive, text: "Right on time!"}
```
