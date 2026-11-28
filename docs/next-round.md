# Film engine: where we stopped and how to continue

Written 19 Nov 2026 at the end of the lanes round (lead: Claude, auto-video session). Read this first, then
`docs/gaps.md` (every known gap with its status) and `docs/architecture.md` (how the engine is built).

## State at Round 16 (27 Nov 2026, main `6762822` + `r16-wrap`)

- **All wind-down gaps `WD1`–`WD16` and `H3` are now Fixed** (see `docs/gaps.md` "WD. Open at wind-down" and "Round 16").
- **SDK unseen-story validation passed 4/4** (`tests/test_sdk_stories.py`: `garden_visit`, `living_room_evening` dusk, `park_meetup`, `street_hello` — authored with only `set` + `cast` + `action` + `edits: {cut: {auto: true}}`, 0 custom cameras, 0 hand-tuned coordinates): 0 compile problems, 0 least-bad, 4/4 full G0–G3 gates passed; rendered playable MP4 `/Volumes/Mervin Praison/praisonai-motion-tmp/sdk-r16/living_room_evening.mp4` and review page `/Volumes/Mervin Praison/praisonai-motion-tmp/review-r16/index.html`.
- **Bundled films (`9` films):** `0` film errors in `bin/film preflight`; **7/9 films at 0 least-bad** (`3` least-bad total, down from `5`: `demo-worlds 2.4 s` 1, `park-day 2.4/5.79 s` 2); strict xfails down `13 -> 7`; Stage 1 & Stage 2 (9/9 films) green; `479/479` mutations valid; all Mac pixel-reference tests passing on `6762822`.
- **What remains open for a future round (optional polish):**
  1. Remaining 3 least-bad shots (`demo-worlds 2.4 s` kettle-on-stove; `park-day 2.4 s` & `5.79 s` fence/swing behind Nana — tracked in `V1`/`RS6b`).
  2. Legacy Stage 3 tests whose fixture contracts predate Round 10–12 (`test_gate.py` `ok.yaml` unpinned `wide` vs hand-pin adjust, `test_film_cams.py` non-exact pin assertions, `test_film.py` older fixtures that already failed at `b255544`).
  3. Full re-render of all 9 example films if a fresh Round 16 showcase/benchmark video set is wanted.

## 0. State at integrate3 (verify, 22 Nov 2026)

Branch `integrate3` = 63aad70 (guard runner, speed, engine-r4, restage-e16) + the verify commits + gaps6 (862db71).

| What | State |
|---|---|
| Pixel references | re-recorded on the Mac at 63aad70+ (1b41c60): every changed key traced (restage-e16's own recording 47193d2, fixes-r5's 48cf0c1 for draw human#5/#12/leo, or engine-r4's set 153050a..57ed228: park-day cam:low/rise/pair/cut, miras-letter cam:low, street-corner wide/pair/cut). After the gaps6 merge (a4e3017) a re-record changed nothing |
| Full suite (non-pixel) | a4e3017 on the Spark, -n 10: 11 failed, 506 passed, 2 skipped, 2 xfailed in 31 min; the same 11 fail on the Mac. Now strict xfails (`tests/conftest.py` KNOWN_FAILURES, docs/gaps.md V1-V3) |
| Pixel tests (Mac) | old-film references, cams, life and frames_match_the_reference pass (v3-refs2, v3-refs3) |
| "Sync API inside the asyncio loop" | 0 at a4e3017. 3a7980a (R4-10) left 8 in test_package.py; fixed by sharing bin/film's Chromium in package/sets/cast fixtures (R4-10b, 9a1dfd2) |
| Mutations (massedcomputemain, --baseline) | 63b, R5-5a, R5-5b CAUGHT |
| Guard fix | the runner killed a busy suite as stalled (J7): output now counts bytes (pytest's dot line), CPU keeps exited children's seconds (272f2b4) |

Open: V1 (park-day/street-corner least-bad shots, older than this round: fail at 48cf0c1), V2 (demo-street least-bad
9.89/11.97 s, from the restage 3adc7cd), V3 (demo-life no bubble at 12.58 s), E16b, R4-5b, J6/M partly (gaps6), P61.

## 1. Where things are

| What | State |
|---|---|
| `main` | `5e73c66`, pushed to GitHub (`origin`) and GitLab (`gitlab`) |
| What `main` now holds | the lane-film engine (115 commits) and five idea lanes merged on top: park fixes, worlds, cameras, life + looks, characters |
| Full test suite | at `1563497`: 386 passed. The 3 failures seen on Linux (pixel hashes and one bubble test) pass on the Mac. The one real failure (set sheet) is fixed in `f263dde`. At `5e73c66` the changed test files gave 308 passed; the only failure was the Linux-only bubble test, which passes on the Mac |
| Mutation check | all 193 mutations in `tools/mutate.py` are caught. 22 needed a stronger test first (merged in `b3974b3` and `5e73c66`). None void |
| Board | lead card 56068 is still running ("next engine round"); lane cards 56010, 56071, 56072, 56073, 56075 and the check cards 56119, 56144, 56145, 56146, 56147 are released as done |

## 2. What each lane added (one line each; detail in `docs/architecture.md`)

- **Park fixes (lane-park):** feet sampled every 0.125 s (P54), fliers judged against a prop's pieces (P55), closing shot three-quarter with nothing tall behind the head (P56), feet judged against a prop's own top edge (P59). Merged at `f82b831`.
- **Worlds (ideas-worlds):** time of day, weather and season presets (`src/env`), backdrops, named actor marks, props placed in words, generated sets (kitchen, street, park), dressing rules, a Fountain screenplay importer (`bin/film from-script`). Merged at `4d283d9`.
- **Cameras (ideas-cams):** named shot sizes, the screen composer (thirds, lead room, headroom), author pins inside the automatic edit, cut on action, camera effects (shake, impulse, roll), blends, a rail camera, director styles (`library/directors/`). Merged at `1619c8b`.
- **Life + looks (ideas-life):** seeded blinks and breathing, mood blending on the face, eases on every key, anticipation and squash, the `keys` action, and "looks" (twos, boil, wobble, palette remap; storybook and crisp presets). Merged at `5487404`.
- **Characters (ideas-chars):** palettes and themes, proportions and body styles (chibi, lanky, realistic), outfits and variants, hair and accessories as part plugins, seed pools, a seeded crowd, four-legged species (fox, rabbit). Merged at `215ffa4`.
- **Fixes made while merging:** schema allows a film prop without `type:` (`7980e15`); pins (`71e3018`); face-best retry when a later shot has no clean angle (E15, `cdc6a6d`); demo-cams, demo-street and demo-chars restaged (`e86f3d0`, `c2f2809`, `d94733e`, `fc3de32`); dusk keeps the grass textured (W25, `71c8a50`); references re-recorded only after proving the merge changed no old frame (`45b7971`, `5fd97c0`, `1563497`); set sheet regenerated (`f263dde`).

## 3. Example films (rendered from the merged code and reviewed at full size)

- Review page: https://claude.ai/artifact/Jw6vxGKsgcRcgGLiqraDW5 (round 1, from `c2f2809`: demo-cams cut and hand, demo-chars, demo-life, demo-worlds, demo-street, park-day).
- Files: `/Volumes/Mervin Praison/praisonai-motion-tmp/examples/<film>/` (MP4, `sheet.jpg`, stills named for the feature they show, `review.md`).
- Round 2 (from `5e73c66`): only `films/demo-chars.yaml` and `src/env/dusk.js` changed since round 1, so only demo-chars
  was re-rendered (`/Volumes/Mervin Praison/praisonai-motion-tmp/examples-v2/demo-chars/`, 17.2 s, 5 shots, sha
  `870b913b702d`; section 8 of the review page). demo-cams was re-rendered as a control and came out byte for byte the
  same as round 1 (sha `3584f02c35d4`, 0 of 393 frames differ), so the round-1 reviews of the other films still stand.
  Round 2 result: dusk shows, the grass keeps its texture, the fifth shot works, Mira's face reads at 4 s, Lin's skin no
  longer reads grey. Still wrong: Bo still reads as standing on the roof (same `at: [140,172]`, feet on the roof's top
  edge), the crowd stands in one clump, Lin's two-line bubble has no tail, Bo frowns on his happy last line.
- Timeline page of the whole round: https://claude.ai/artifact/H1f8e4nNp6HZKyFQNcDiBu
- Both pages are archived in the private `claude-artifacts` repo (project auto-video).

## 4. Next round: what the films show, in priority order

Each item was seen in more than one film, so it belongs in the engine, not in a demo's staging. Times refer to the
round-1 renders listed above.

1. **Faces frown on happy or neutral lines** (5 of 7 films). Mira on "Hello, Sam!" and "What a jump!" (demo-cams 4-11 s),
   Nana on "Listen to that rain." (demo-worlds 6.3 s), Ada on "Fresh bread for the bench!" (demo-street 10.5 s), Nana
   walking (park-day 6 s). The resting brow reads as angry. Start in the face drawing (`src/kinds/human.js` face parts)
   and the mood weights from the life lane (`mood_in`, the `say` mood). Test: measure the brow angle on rendered
   frames for a neutral and a happy line; a mutation that restores the old brow must fail it.
2. **The automatic cut shows the listener's back from high cameras** (films 1, 3, 4, 6, 7). Sam in both demo-cams
   two-shots, Mira in most demo-life conversation shots, Nana while Leo says "Look, Nana! A bird!" (park-day). The
   speaker-face rule passes because only the speaker is judged. Start in `src/edit.js` (the face rules and the
   two-shot choice). Rule to add: in a conversation two-shot, both faces at least partly visible, or a reason in
   `--explain-edit`. Test on demo-life and park-day with the measured face share.
3. **Hands and props touching faces.** Mira's wave over Sam's face (demo-cams hand 13.5 s), Sam's fist at Ada's face
   (demo-street 13.5 s), the swing seat on Mira's head (demo-cams 7.5 s). The prop-at-face rule covers props, not
   another actor's hand; the wave picks no target direction.
4. **Night interiors lit like day** (demo-worlds): the outside is night, the kitchen is bright. The `env` grade applies
   to the ground and sky; the room's walls and floor need the same grade (or a lamp-lit falloff).
5. **Drawing order: a person behind a building reads as standing on its roof** (Bo in demo-chars at 1.2 s; confirmed
   still there in round 2, `bo-roof-v1-left-v2-right-01.2s.png`). His feet end exactly on the roof's top edge in that
   camera: a tangency the feet-touch rule (S25, P59) does not judge for a building's roof line, or a depth-sort case
   for tall props (`src/stage.js`). Quick demo fix: move Bo's `at:`. Engine fix: extend the feet-on-an-outline rule to
   roof edges, with a test on demo-chars at 1.2 s.
6. Smaller ones seen once: Lin's darkest palette skin reads grey (demo-chars), a two-line bubble without a tail and a
   bubble tail drawn edge-on (C10), Rex after landing reads as standing in the planter (demo-cams hand 10.3 s), Ada
   crossing beside the zebra on red (demo-street 4.5 s), the surprised face not reading from a high camera
   (demo-life 5.6 s), a lamp base cut by the top edge in a close-up (demo-worlds 6.3 s).

Open rows in `docs/gaps.md` at `5e73c66`: 51 not yet fixed or not yet re-checked on a fresh render (103 fixed).
Among them, the ones the round-1 films still show: P58 (fence behind a walking head), P60 (one lens at the face's
edge mid-film), P61 (swing leg behind a head), P62 (head touching a canopy), S22-S24 and S28 (street-corner bench and
Rex), C10 (bubble tail), H2, H4, H6, H8, H11, L16, L17.

## 5. How to run the checks (what worked)

**On the Mac:** `python3 -m pytest tests -q -n 2` in the repo. Set `FILM_PAGE_TIMEOUT_MS=240000`; the 30 s default
fails page loads at high load (gap H11: raise the default or scale it with the film). Put temp files on the external
drive: `TMPDIR="/Volumes/Mervin Praison/praisonai-motion-tmp/tmp"` and `--basetemp=...`. The Mac disk sits at
1-2% free and swap grows to 20-27 GB when several sessions run; keep heavy runs off it.

**On the DGX Spark (`ssh dgxspark`, ARM64, 20 cores, 121 GB):** set up in `~/film-check/`: a venv with Playwright
1.58.0 (Chromium 1208, the Mac's build), Pillow 12.2.0, PyYAML 6.0.3, pytest 9.0.3, pytest-xdist 3.8.0.
`jsonschema` is not installed, so the schema test skips there. Code goes over as a git bundle
(`git bundle create x.bundle integrate` → `scp` → `git clone -b integrate x.bundle <dir>`). A `llama-server` belongs
to someone else and can hold most of the RAM and the GPU: never touch it, pause runs when `free -g` shows under 5 GB
available. The full suite at `-n 8` took 1 h 34 min.

**On massedcomputemain (`ssh massedcomputemain`, x86_64, 14 cores, 47 GB, two idle RTX A6000):** same setup in
`~/film-check/` (Chromium system libraries installed with `sudo playwright install-deps chromium`). No ffmpeg.

**Linux versus Mac (fixed on branch `fonts`, docs/gaps.md "X. Same pixels on Mac and Linux"):** bundled fonts make layout identical everywhere; the pixel reference compares 4x4 blocks within 32/255 when the hash differs. Before that fix, tests that compare stored pixel hashes or drawing fingerprints (`test_film_frames_match_the_reference`,
the old-film reference tests) and the bubble-size test fail on Linux because text draws differently. They pass on the
Mac. Run everything else remotely and only those on the Mac (`-n 1`). **Since textlx (22 Nov, docs/gaps.md X2) shots
with text render final on the Linux hosts too:** a film render needs no Mac (`--hosts dgxspark:3,massedcomputemain`);
`--text-on-mac` brings the old rule back.

**Mutations:** `python3 tools/mutate.py --baseline -n 2 <ids>` (the list is data: `tools/mutations/<area>.yaml`, one file per gaps-id prefix, loaded as one list; **add your mutation in its own area file** (e.g. `tools/mutations/p.yaml` for a P row, or a new `<area>.yaml`), never one shared file: that conflicted on every merge) (one worktree per runner, because it edits `src/`).
`--baseline` first runs the tests unmutated, so a broken machine shows as "fails unmutated", not as a catch. The
runner counts a page time-out or a full disk as VOID (`5a585f4`); before that fix one "catch" was
`No space left on device`. A guarded driver that pauses on the 5-minute load average (over 150), swap and disk, and
re-queues an id if the Chromium build disappears, is described in card 56145's notes.

**Faster checks (speed lane):**
- *Frame and measurement cache* (`bin/filmcache.py`): every frame (`bin/film` sheet, compare) and measurement
  (`measure_frame`, `paper_share`, the whole measured edit of `check`) is stored in `out/film-cache/` under the built
  page's hash (core + src + library + spec), the size, the machine and Chromium version, the clip, the time and the hash
  of the measuring code (bin/film). Any change gives new keys, so nothing is invalidated by hand. Shared by every xdist
  worker and every run (atomic writes). `FILM_CACHE=0` off, `FILM_CACHE_DIR` elsewhere, `FILM_CACHE_VERIFY=1` recompute
  and fail on any difference.
- *Test impact* (`tools/impact.py --since REV [--explain] [--run -- -n 12]`): the tests that ran each changed function
  (Chromium coverage for src/*.js, sys.monitoring for bin/ and tools/ Python, opened files for films/library/fixtures),
  from `tests/impact-record.json.gz`. Unknown or new engine files mean the full suite. Re-record after big changes:
  `FILM_CACHE=0 FILM_IMPACT_RECORD=out/impact/raw python3 -m pytest tests -n 12` (Python 3.12+), then
  `python3 tools/impact.py --merge out/impact/raw`.
- *Watchdog*: a test running past `FILM_TEST_TIMEOUT` seconds (default 10800; 0 off) writes every thread's stack to
  `out/test-timeouts.log` and ends its worker (xdist reports the crash). The impact record run of 21 Nov stalled 2 h at 81%
  (FILM_CACHE=0, so not the cache, which has no lock); the record holds the 425 of 441 tests it finished.
- *Mutation impact*: `python3 tools/mutate.py --changed-since REV` runs only the mutations with a pattern in a changed file.

## 5b. Running long jobs (rules; 21 Nov 2026, after runs hung 2-5 h unseen)

Every run longer than 2 minutes goes through the guarded runner, on any host:

    tools/run.py --host mac|dgxspark|massedcomputemain --timeout SEC --name NAME -- CMD     (also: bin/film run ...)
    tools/runs.py [--kill-stale]                                                            (also: bin/film ps)

- **Hard timeout, both sides.** The runner kills the run at `--timeout`; a remote run also has `timeout -k 30 SEC` on
  the far side, so it ends even if the Mac or the ssh link dies.
- **Stall kill.** No output and under 2% CPU (the run's whole process tree) for 10 minutes (`stall_minutes`,
  `--stall-minutes`): killed, marked `stalled`, exit 125. Timeout: exit 124. Refused: exit 3.
- **Host caps by CPUs** (`tools/hosts.yaml`; 22 Nov, gaps J9): a run says what it needs with `--cpus N` (pytest
  `-n N`: about N; default 2, `--light` 0). It starts only when the 5-minute load + the cpus of our runs started in the
  last 5 minutes (the load does not show them yet) + N stays under `max_load`. `--host auto` picks the host with the
  most free cpus; `--wait SEC` queues a refused run instead of a retry loop. `max_heavy` (8) is a backstop only. Why:
  a 20-core host at load 8 refused runs because two were live, while another host ran at load 22.
- **Record:** `out/runs/NAME.json` (host, pids, start, last output, state running/done/failed/timeout/stalled) and
  `out/runs/NAME.log`; `~/.film-runs/` points at every worktree's records, so `tools/runs.py` shows them all.
- **Remote:** the checkout is synced with `rsync -a --delete --exclude .git --exclude out` to `~/film-check/NAME`, then
  run in the venv `~/film-check/venv`. Pixel-reference tests run on the Mac only.
- **Agents:** start runs with Bash `run_in_background` (and `tools/run.py`), never `nohup`, `&` or a plain `ssh`.
  Never end a turn "waiting for" a run you did not start in the background in this turn: a run nothing tracks wakes
  nobody when it hangs or finishes. If you must stop, release the card with the run's name and `tools/runs.py` line.
- **Output is bytes, not lines** (J7, 22 Nov): pytest -q's dot line can take over 10 min to end; the runner counts any
  bytes as output and keeps exited children's CPU, so a busy xdist suite is never killed as stalled. A refused run
  (host over its cap) prints why and exits 3: do not filter that line away with grep.
- **Split, do not repeat:** one suite may be split by test across two hosts under their caps (different tests each);
  running the same tests on a second host to confirm is still not done.
- **One host per verification.** The same tests are not re-run on a second or third host to confirm a pass; pick the
  host, run once, read the result. Mutations run in their own worktree.
- **Orphans:** `tools/runs.py` lists our film-check / pytest / headless_shell processes with no live run record,
  older than `orphan_seconds` (2 h); `--kill-stale` kills them and runs whose runner died or that are past their
  timeout. It never touches processes outside `~/film-check` or a praisonai-motion checkout (the Spark's
  llama-server is not ours).
- Guarded by tests/test_run_guard.py (hang killed at the timeout, a silent run stalled, a busy silent run kept, load
  and heavy-run caps refuse) and mutations J1-J4 in tools/mutations/j.yaml (docs/gaps.md "J").
- **Killing a run kills its remote job** (P1, 22 Nov): a runner that gets TERM/INT/HUP kills its far-side job first
  (by its process group, else by its run folder; within 12 s), then exits; a parent killing a tree waits up to 20 s for
  a runner in it before KILL. `tools/runs.py` lists a remote job in `~/film-check/NAME` whose run has no live runner as
  RUNNERLESS at once, and `--kill-stale` kills it by its folder.
- **Light runs and priority** (P2, P4): a `--light` run is judged against `max_load_light` (hosts.yaml), so `bin/film
  preflight` itself starts on a busy Mac. `--priority N`: queued runs of a higher priority start first (preflight uses
  10). `--prefer HOST [--prefer-wait S]`: with `--host auto`, take that host when it admits the run (a warm cache).
  Local runs share `cache_dir` (~/.film-cache) as FILM_CACHE_DIR. Mutations P1a-P4a (tools/mutations/pf.yaml).

**Tests in stages (22 Nov, J10): `bin/film test [--stage 1|2|3] [--since REF] [--dry-run] [FILM...]`.** Tests run like
the films: a few seconds first, then film by film, never one hour-long run that reports nothing until the end (the full
suite at -n 12 ran 60 min, was killed at 73 % in -q mode and printed no reasons). Stages are entries in
`tools/test_stages.yaml`; `tools/stagetest.py` runs them in order and stops at the first failing stage.

| Stage | What | Where |
|---|---|---|
| 1 fast + changed (target ≤ 3 min) | tests measured under `fast_max_seconds` (5 s) that opened no browser page, + the tests `tools/impact.py` maps to the files changed since `--since` (default: the merge-base with main; at most `impact_max`, film tests left to stage 2) | the Mac, one guarded job |
| 2 film by film | one job per film (`films/*.yaml`, or the FILMs named): the tests whose `[param]` names the film, each `-x`; the first failing film kills the others and prints its reason | `tools/run.py --host auto --cpus 2 --wait`, spread over the 3 hosts |
| 3 the rest | everything stages 1-2 did not run, one job per test file (test_film.py in chunks of 80); the Mac-only pixel-reference tests (`mac_only:`) in a job on the Mac | `--host auto` |

- **Streaming:** every job is `pytest -v -rfE --tb=line`; `tools/pytest_stream.py` (loaded by tests/conftest.py) prints
  `FAILED <id> (<phase>): <one-line reason>` the moment a report arrives, flushed, so a killed or timed-out run still
  leaves its reasons in `out/runs/NAME.log`; `bin/film test` echoes each one at once with the job's name.
- **Fast is measured, not declared:** with `FILM_TEST_TIMES=1` each test also prints `TIME <s> page=<0|1> <id>`
  (seconds over setup + call + teardown; page = it called playwright's `new_page`). They are kept in
  `out/test-times.json` over the seed `tools/test_times.json`; a test that once opened a page stays a page test; a test
  never measured is not fast (it runs in stage 2 or 3 and is measured there).
- **Summary per stage:** `STAGE N name: PASSED|FAILED, T tests run, F failed, S s, hosts h xN`. A job that exited 0
  but ran no test is NOT VERIFIED, never a pass; a refused job (exit 3) fails the stage. Exit: 0 green, 1 a stage
  failed, 3 refused, 2 bad arguments.
- Measured (22 Nov, Mac at load 10-15): stage 1 = 94 fast tests, 24 s in its guarded job (32 s with collection).
  The seed `tools/test_times.json` came from one timed run of the 178 non-film, non-page-recorded tests on dgxspark
  (run stagetest-seed2, 8 min: 94 fast, 66 opened a page, 18 slow). New tests are learned on their first run.
- Guarded by tests/test_stagetest.py (fake commands, no browser) and mutations J10a-h.

## 5c. How a round runs (preflight, lanes, merge flow, changed-shot review; 22 Nov 2026)

1. **Preflight** `bin/film preflight [FILM...] [--fast] [--no-resume]`: every cheap check (host health, mutations,
   compile, gate G0-G3, least-bad, preqa) into one register `out/preflight/issues.yaml`, each row with its owner lane.
   Steps are entries in `tools/preflight.yaml`. Fast: priority 10; a film's steps go to the host its last pass ran on
   (warm film cache, `out/preflight/last.json`), the slowest film starts first; unchanged inputs are `fresh` (4.7 s).
2. **Lanes** fix what the register names, each on its own branch and worktree, and commit there; preflight again.
3. **Merge flow** `bin/film flow tools/flows/merge.yaml BRANCH...`: in order, each branch is merged into a detached
   merge worktree at origin/main, then `tools/mutate.py --check` and `bin/film test --stage 1 --since HEAD^1`. A
   conflict aborts (never resolved in code; only `tools/mutations/*.yaml` and `docs/gaps.md` are union-merged, with a
   duplicate name/id check). A failure stops the branches after it. main goes to origin and gitlab only when all pass.
4. **Changed-shot review**: `bin/film shots FILM.yaml --edit cut` lists which shots changed (no cached clip);
   `bin/film render ... --cached DIR` renders only those; review their stills. `tools/flows/round.yaml` runs it all.
Runners: the generic package `praisonai_motion/` (flow, preflight). Tests: tests/test_flow_pkg.py, tests/test_merge_flow.py.

## 6. Things that went wrong, so they do not again

- The Mac disk filled (11:50, 18 Nov) and later fell to 3.6 GB from swap growth; a lane stop at 8 GB free and temp
  files on the external drive kept runs safe.
- Another session deleted `~/Library/Caches/ms-playwright/chromium_headless_shell-1208` by hand (09:10, 19 Nov) and
  every page test failed with "Executable doesn't exist". Do not clean that folder.
- Guards that paused on the 1-minute load average kept stopping runs for spikes; the 5-minute average works.
- A pytest summary line is cut to the terminal width, which hid the reason for a failure; read each test's report.
- Several "all caught" counts from the lanes were not true until re-run with the fixed runner (22 mutations were
  missed: the rule was masked by another rule or no film exercised it).

## 7. Branches and worktrees left in place (all merged into `main`; nothing deleted)

Worktrees under `~/praisonai-motion-wt/`: cast, film, park, sets, ideas-cams, ideas-chars, ideas-life, ideas-worlds,
fix-demo-worlds, integrate, suite, suite-fixes, examples, mut-1, mut-1-fixes, mut-1b-fixes, mut-2, mut-2-fixes,
mut-3, mut-3-fixes. Remote copies: `~/film-check/` on dgxspark and massedcomputemain. The main checkout has two
uncommitted files that are not ours (`scenes/sorter/scene.yaml`, `scenes/sorter/sorter.html`).

## 8. Open items outside this repo (for whoever picks this up)

- **No agent or run is active.** All agents of this round were stopped on 19 Nov 2026 at about 15:30, and no test,
  mutation or render process is left on the Mac, the DGX Spark or massedcomputemain.
- **Board:** lead card 56068 is left as **waiting** with the next step "resume from docs/next-round.md". Card 55995
  ("Film lane 3: feetOnTop + propAtHead, tea-time …") is an older lane-film card still marked waiting; its work went
  into lane-film, which is merged. Read its notes, then release it as done or move what is left into section 4.
- **auto-video sound effects** (the request that started this session): built and pushed on the auto-video branch
  `feat/motion-video-only-cut` (`sdk/python/auto_video/sfx`, `auto-video sfx bank|events|plan|preview|mix|check|measure`,
  `sfx: {}` in a reel's YAML, skill `.agents/skills/sound-effects/`, `docs/sound-effects.md`). It is not merged to
  auto-video `main`.
- **auto-video test suite is red** in the newest `./bin/verify-claim` run (19 Nov 14:37, HEAD `72b7f81`: 7,093 tests,
  pytest exited 1). The working tree holds other sessions' uncommitted work (for example `modeltest.py`), and an
  earlier red run named `test_modeltest_images.py::test_ocr_scorer_says_not_verified_when_the_reader_cannot_read_the_layout`.
  It is not film-engine or sound-effects code, but nobody may claim auto-video green until a fresh `verify-claim`
  passes.
- **Unanswered owner question:** on 19 Nov the owner wrote "this has old design https://ppt.praison.ai/" and then
  interrupted before saying what to do. Nothing was looked at or changed. Ask the owner what they want there.
- **Machines:** the remote venvs and clones in `~/film-check/` on dgxspark and massedcomputemain can be reused; they
  hold `integrate` at `5e73c66` (refresh with a new bundle). Nothing there needs cleaning.

## 9. To start the next round

1. Pull `main`. Read this file and `docs/gaps.md`.
2. Pick item 1 or 2 of section 4. Write the measured test first and watch it fail on the current demo film.
3. Fix in the engine, add a mutation for the new rule to `tools/mutate.py`, confirm it is CAUGHT.
4. Run the full suite on the Spark, the pixel-reference tests on the Mac.
5. Re-render the affected demo films, review the stills at full size, and add a section to the examples page.

## State at 22 Nov 2026, late (main d690e9e): where to resume

- **Score trend** (reviewer faults per minute, all 9 films): round 9 20.9, round 10 16.5, round 11 12.4. Least-bad shots
  12 at round 11's start, 5 now (demo-worlds 1, park-day 3, tea-time 1). Pages: Film Review Round 11
  (https://claude.ai/artifact/QTLn5qDVhZvEjGKJ66GRCd), status (https://claude.ai/artifact/EUGS8KuWw9KFEG6FBSRgRc).
- **How a round runs** (above): `bin/film preflight` lists every issue first; one lane per area fixes it in shared
  code with a failing-first test and a mutation; each lane is merged with `bin/film flow tools/flows/merge.yaml
  BRANCH` (pushes main only if the mutation check and stage 1 pass); round review reads only changed shots.
- **Open, in order** (details in docs/gaps.md):
  1. park-day: the 10 s wide (a lamp post through an empty part of the frame; the swing leg's foot inside Nana's head
     at ~11.0 s, between the edit's judge times: a tangency rule or more judge times), Leo's back at 30.5/36.5 s.
  2. tea-time 2.4 s: the tighter least-bad shot cuts the stove and fridge (R11a strict xfail): staging or the cascade.
  3. miras-letter 12.5 s: the at_box pin shows Mira's back (the author's camera looks from behind her new spot).
  4. demo-cams hand edit: the closing wide (4 faults), the glide, 1.9 s pair, 7.6 s sam_ots_in (Round 12).
  5. Rules with low catch rate on the labels: interpenetration (screen overlaps, needs a screen-overlap rule),
     action_seen (cal2), "one half of the frame empty" (new measure).
  6. preflight after an engine change: bounded by the slowest cold cut (OP).
  7. auto-video's opt-in flow engine is on branch feat/praisonai-motion-flow (not merged; owner's call).

## State at 26 Nov 2026 (Round 13, main `431d2a2`+)

- **Merged in Round 13** (all stage 1 + `mutate.py --check` green, 443 mutations):
  - **WD1** (`431d2a2`): `tallBehind` slanted rod into head (`y1 > fb[1] + 0.25*hh`) + `tall_behind.js` `walkTimes` on moving/arriving (`WD1a`/`WD1b` CAUGHT). Fixed park-day `10.5-12.5 s` (swing leg + lamp post).
  - **WD2** (`b236f23`): `src/standards/gesture_open.js` clamps wave/point pre-turns into the held half (`WD2a`/`WD2b` CAUGHT). Fixed park-day `33.5 s` (Pip crown overlap, `32.48 s` least-bad cleared) and `35.5-36.5 s` (Leo full front face); `30.5 s` insert still shows non-subject Leo from behind from `yaw 335`.
  - **WD6** (`d3c591f`): `src/stage.js` `window.__faceBoxes` includes `an.eye` + `an.mouth` (`WD6a` CAUGHT). `demo-chars` now passes G0-G3 gate (71.3 s).
  - **P3 + WD10** (`b545b92`): `paper_at_frame_edge` proved (`R1q` CAUGHT -> 0 unproven rules in preqa) and `src/checks/judge_half_empty.py` added (`WD10a` CAUGHT).
  - **Repo hygiene (WD11-WD14, WD16, WD-D)**: `docs/fable-motion-playbook.md` on `main` (`cd0ab2e`, wip branch deleted), stale worktrees & `speed` branch removed, `feat/praisonai-motion-flow` merged to `auto-video` `main` (`b8bed60`, 122 tests passed), and 52 of 102 WD-D rows closed (including `P60`, `P62` verified at full size on `examples-r13/park-day/`).
- **Still open for Round 14 (in order):**
  1. `park-day` `30.5 s`: non-subject Leo's back in Nana's wave insert (`back_of_head` on non-subject main actors in frame).
  2. `tea-time` `2.4 s` (WD3, R11a strict xfail) & `14.17 s` (`back of cat's head` in solo fallback).
  3. `miras-letter` `9.7-12.9 s` `at_box` pin (WD4/WD7): Mira turns 180 deg inside the pin and `box` blocks south angles.
  4. `demo-cams` `hand` edit (WD5): `glide` (3 faults), `1.9-6.6 s pair` (overlaps Sam's 5.8 s turn), `12.8 s wide` (3 faults).
  5. Rules with low catch rate: screen-overlap rule on drawn pixels (WD8), `action_seen` (WD9), cold preflight speed (WD15).

## State at 26 Nov 2026, late (Round 14, main `1314e32`+)

- **Merged in Round 14** (all stage 1 + `mutate.py --check` green, 452 mutations / 0 missed patterns, pushed to `origin` + `gitlab`):
  - **S17** (`9f09de9` + `r14-s17-fix`): `src/actions/sit.js` avoids standing actors (`PM.film.actorFeet`, 2-unit margin matching prop solids; `S17a` CAUGHT; `street-corner` 0 least-bad).
  - **P-B3 + R11** (`0f1462f`): `tools/run.py` `PgidStripper` preserves first output line and EOF tail (`PB3a` CAUGHT); `bin/film_chromium.screenshot` shared retry helper wired across all screenshot sites (`R11b` CAUGHT).
  - **H6 + L14** (`7b931e6`): 3D pointy fox ears in `src/kinds/quad.js` (`H6a` CAUGHT, full-size 8-heading sheet verified at `examples-r14/fox-sheet.png`); animal `blink` + `breathe` in `CAST.animalEyes`, `quadKind`, `bird.js` (`L14a`/`L14b` CAUGHT).
  - **H8** (`3b91403`): `PM.film.backgroundOnly` excludes background-only crowd wanderers from `film.edgeCut` and `src/edit.js` `castIds` (`H8a` CAUGHT).
  - **WD8 + WD9 + Judge fix** (`75a8352`, `1314e32`): `judge_draw_through.py` catches solid foreground props across upper body (`WD8a` CAUGHT); `action_seen.js` checks action doer on spoken action lines (`WD9a` CAUGHT); `bin/film_judge.py` `JudgeCtx.subjects` includes speakers and `tests/test_judge.py` restored to 7/7 green (`PJ1` CAUGHT); `test_rules_g.py` skips `exact: true` pins (`RN12b`).
  - **WD-D register:** 59 of 102 rows closed (including `W1` already fixed by M12), 43 confirmed Open.
- **Verification:** 9/9 Stage 2 film suites passed (0 failures); 34/34 R13/R14/standards/modular tests passed; 7/7 `tests/test_judge.py` passed; full `bin/film preflight` dropped errors `24 -> 23`.
- **Still open for Round 15:**
  1. Staging/pin compromises requiring deeper staging or owner pin decisions: `park-day` `30.5 s` (WD2 — adding `beat.other` to `back_of_head` regressed least-bad `5 -> 8`, dropped), `tea-time` `2.4 s` / `14.17 s` (WD3), `miras-letter` `at_box` pin (WD4/WD7), `demo-cams` `hand` pins (WD5).
  2. Infrastructure/maintenance: cold preflight speed (WD15) and traced Mac pixel-reference refresh (`H3`, 6 stale-ref diffs from intentional Round 11–14 changes since `6b95148`).

## State at 26 Nov 2026 (Round 15 robustness pass)

- **Merged in `r15-robustness`** (`460` mutations, 0 patterns missed; all 10 new/updated mutations `R15a`–`R15h`, `SCR1a`, `CAL2b` CAUGHT; `_least_bad` = 5, 0 regressions):
  - `src/standards/conversation_v.js` (`R15a`, `R15b`): `max(H, partner.H)` separation (fixes all 7 `bin/film new` library starters) + `W.bounds` check (no off-board stops).
  - `src/stage.js` (`R15c`, `SCR1a`): seated `st.front` draw-order override restricted to non-roofed seats (`q.box[1][2] <= a.box[1][2]`), fixing `bus_stop` shelter roof/back draw order.
  - `tools/preqa/rule_verdicts.py`, `label_verdicts.py`, `src/rules/empty_frame.js` (`R15d`, `R15e`, `CAL2b`): `cam.hide` + OTS `skip` consistency (clears 4 false `demo-cams` preflight errors).
  - `src/rules/action_seen.js` (`R15f`): preserve `'keys'` stem.
  - `tools/preflight_hooks.py`: accept valid alpha-prefix IDs (`HANDa..c`, `STGa..c`, clearing 6 false `mutation_no_id` warnings).
  - `tools/stagetest.py` & `tools/test_stages.yaml` (`R15g`, `R15h`): Stage 2 slowest-first + `timeout: 1800`; Stage 3 `max_parallel: 8` + `wait: 1800`.
  - `bin/film_chromium.py`: clamp `tries >= 1`; removed stale `park-day` strict xfail `test_park_day_flights_hold_a_landmark` and leftover `tests/test_zz_fk3_probe.py`; synced `test_registries.py`, `test_preqa.py`, `test_render_shots.py`, `test_film_r4.py`, and `_pinned_shot`.
