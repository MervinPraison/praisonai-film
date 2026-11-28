# Reference: "The Fable 5.2 Motion Playbook" (Florence, @flxrnc)

- **Source:** https://x.com/flxrnc/status/2120207374250049675 (X Article, November 2026)
- **What it is:** 9 lessons from making about 40 code-drawn films with Claude Fable 5.2: one self-contained HTML file per film (three.js), rendered frame by frame to MP4. The mascot, Clawd, plays every part.
- **Status here:** reference only. Nothing below is built in praisonai-motion yet. This page lists what the article teaches and where it maps onto this repo, to plan from later.

This is a summary in our words. Read the original for the full prompts and films.

## The core idea: the score is the clock

The headline film ("Encore") is 39.18 s, 2,351 frames at 60 fps, a seamless loop. It has 496 piano notes, with a tempo that ramps from 172 to 284 bpm, all synthesized in code.

A single list of notes drives every hop, key press and cut, so picture and music cannot drift. Nothing is timed by hand. Rule: write the timing file first. It is the master clock and everything else is computed from it.

## The render contract

Every film exposes one pure function:
- `window.renderAt(t)` draws exactly time `t`, with no wall clock, no unseeded random and no state carried between frames;
- `window.__ready = true` is set only after fonts, models and textures have loaded;
- a `?render=1` query turns off the live animation loop.

With that contract, an agent can draw, check and fix any single frame.

**Render:** headless Chromium on the GPU (Playwright), one screenshot per frame from `renderAt(i / fps)` for frames 0 to N-1, piped into ffmpeg (libx264, yuv420p, faststart). Do not screen-record: it drops frames.

**Motion blur:** average 8 to 32 sub-frames per frame. Encore used 32 sub-frames with a 0.45 shutter, about 19 min for 2,351 frames on an RTX 4060 Ti.

## The 9 lessons

1. **Effort.** Use High; Max is about 3x the cost and not reliably better. In one test, Max ran out of its 128K thinking tokens and drew nothing.
   - Cited costs per task: Low $3.10, Medium $3.80, High $9.08, Xhigh $14.83, Max $26.54.
   - Plan and iterate at Medium, then switch to High for the build.
2. **Numbers beat adjectives.** Replace every adjective with a number:
   - "premium" becomes roughness 0.38 and clearcoat 0.35;
   - "cool" becomes a 3200 K key light and a 7500 K rim light;
   - "smooth" becomes `cubic-bezier(0.16, 1, 0.3, 1)`;
   - "bouncy" becomes a spring with damping 0.5;
   - "fast cuts" becomes a cut on the beat, where frames per beat = fps × 60 / BPM.

   A directed prompt always fills the same slots: SUBJECT, TIME, PALETTE (hex), TYPE, SHOTS, EASING, HOLDS, BANS, QA.
3. **Springs.** The damping ratio decides how a landing feels:
   - 1.0 lands dead still;
   - 0.8 bounces once;
   - 0.5 bounces several times.

   Every spring must be closed-form in `t`, never integrated frame by frame, so seeking to any frame gives the same pose.
4. **Motion QA.** A checker that only looks at stills will pass a frozen film. The fix is to measure motion:
   - `ffmpeg -i film.mp4 -vf freezedetect=n=-60dB:d=0.5 -map 0:v:0 -f null -` on a draft; any freeze you did not ask for is a bug;
   - a seek check: frame 300 rendered cold must equal frame 300 rendered after frame 299;
   - the hero's width in pixels per shot; under the minimum is a bug;
   - a reviewer that did not build the shot;
   - a person who presses play.
5. **Finishing.** Write the timing first and state in the prompt what "done" means, for example "the full MP4 renders and every QA check passes, each reported with its number". Without that, the model sometimes stops early, more often at Low and Medium effort.
6. **Prompt style.** The model follows rules almost too literally. Write fewer, better rules; hard word limits make the prose choppy, and "think less" does nothing at Medium and above.
7. **Blender by script.** Fable can drive Blender headless (`blender -b --factory-startup -P script.py`): build a costume or prop, render a turnaround sheet, look at it, fix clipping, and export a GLB for three.js. Ask for numeric non-intersection checks, and judge the sheet at phone size.
8. **Agent teams.** Give each department its own agent, folder and brief. The reviewer never builds.
   - Write limits as numbers, for example "at most 2 render processes" and "at most 3 revisions per shot". Without numbers, runs started 7 to 10 processes at once.
   - Keep the shared rules under 40 lines; a rulebook that grew to 87,500 words cut output.
   - Agents optimise for the judge, so vary or blind it.
9. **Usage.** Fable uses up plan limits fast. Iterate on Medium and build on High, and pin `--model` in every script, because `claude -p` inherits the model and can bill usage credits without asking.

## Camera and craft rules worth keeping

- **Lenses:** 35 mm for the room, 50 mm for the action, 85 mm for the face, with shallow depth of field.
- **Focus:** follows the hero's real depth on every frame.
- **Hero size:** at least 170 px wide at 1080p in every main shot, measured and reported per shot. First drafts are almost always too wide, so the hero becomes a dot.
- **Cuts:** energy comes from cuts on the beat, not zooms or whip pans. Hold a good angle for a full beat. Comedy and catastrophe play in one locked frame.
- **Design out bugs in the brief.** Example: the falling notes land behind the keys, so they can never clip the mascot.
- **Bans:** list the defaults you dislike, for example glow orbs, purple gradients, and a fade-in on everything.
- **Loop seam:** the last frame flows into frame 0 in pose, velocity, camera and light.
- **Sound:** the final file measures -14 LUFS integrated with true peak at or below -2 dBTP. Measure after the AAC encode, because AAC raises the peak.

## Fix lines from the article's troubleshooting

| Symptom | What to tell the model |
|---|---|
| Stops and offers to continue | Restate "done": the full MP4 renders and every QA check passes with its number |
| Hero is a dot | Minimum hero width in pixels per shot; measure it and report the numbers |
| Frozen graphics pass the checks | Run freezedetect on a 30 fps draft and fix every freeze you did not ask for |
| Preview and render differ | Every spring and motion is closed-form in `t`, with no state carried between frames |
| Limits gone by lunch | Medium for stills and notes, High only for the build; pin `--model` |

## Tools the article names

Remotion (video in React, with agent skills), HyperFrames (HTML to video), mcp-for-blender (set `DISABLE_TELEMETRY=true`), blender-skills (a Claude Code plugin), chrome-devtools-mcp (the agent records its own page), claude-video (`/watch` frames and audio), motion2code (frame-by-frame checks against a reference motion).

## Where this maps onto praisonai-motion (for later, not built)

- **`renderAt(t)` / `__ready` contract** for every scene, plus a seek-determinism test.
- **A timing file as master clock**, with a beat grid computed from BPM.
- **QA tools as commands:** freezedetect, the seek check, the loop-seam check, hero-width per shot, and loudness after encode.
- **Closed-form spring and easing helpers** keyed by damping ratio.
- **A numeric prompt template** with the SUBJECT…QA slots.
- **A reviewer-agent step** that did not build the shot.
