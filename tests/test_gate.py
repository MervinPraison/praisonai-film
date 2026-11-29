"""bin/film gate (bin/film_gate.py, src/checks/): each tier catches a seeded bad film, the gate stops at the first
tier with a problem, every check is a plugin file, and bin/film render refuses a film that has not passed.

Needs Playwright + Chromium. Fixtures: tests/films/gate/ (ok.yaml, night-ok.yaml; the seeding plugins frown.js,
notail.js, badnight.js: each draws one defect the engine itself no longer makes)."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GFX = ROOT / "tests" / "films" / "gate"


def _film_module():
    loader = importlib.machinery.SourceFileLoader("film_cli_gate", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_gate", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


fm = _film_module()
sys.path.insert(0, str(ROOT / "bin"))
import film_gate as gate                       # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


@pytest.fixture(autouse=True)
def _stamps_in_tmp(tmp_path, monkeypatch):
    """Stamps and the override log go to the test's own folder, never the repo's out/."""
    monkeypatch.setattr(gate, "STAMPS", tmp_path / "stamps")
    monkeypatch.setattr(gate, "OVERRIDES", tmp_path / "overrides.log")


OK = (GFX / "ok.yaml").read_text()
NIGHT = (GFX / "night-ok.yaml").read_text()
NEAR = OK.replace("  wide: {preset: master}", "  wide: {preset: master, distance: 60}", 1)   # ben's face 37 px tall at full size, from the front


def _film(tmp_path, text, plugins=(), name="film.yaml"):
    """The fixture text, with the seeding plugins copied next to it."""
    for p in plugins:
        (tmp_path / p).write_text((GFX / p).read_text())
    if plugins:
        text = text.replace("title: ", "plugins: [" + ", ".join(plugins) + "]\ntitle: ", 1)
    f = tmp_path / name
    f.write_text(text)
    return f


def _gate(f, edit="cut"):
    lines = []
    rep = gate.run(fm, f, edit, out=lines.append)
    rep["text"] = "\n".join(lines)
    return rep


def _run_tiers(rep):
    return [t["tier"] for t in rep["tiers"]]


def _seed(old, new, text=OK):
    assert old in text, old
    return text.replace(old, new, 1)


# one seeded mistake per tier: (id, film text, plugins, the tier it stops at, the check that names it, words in the message)
SEEDS = [
    ("G0-unknown-key", _seed("title: Gate", "titel: Gate"), (), "G0", "lint", "unknown key 'titel'"),
    # a third person standing in the bin (eng: ben started in it and walked to ana, which now also overlaps her: actors_overlap
    # stopped G1 without inside_prop's line, so the seed failed on main 4f6eeff)
    ("G1-walker-through-a-prop", _seed("  ben: {from: leo, at: [40, 128], mood: happy}\n", "  ben: {from: leo, at: [40, 128], mood: happy}\n  cy: {from: mira, at: [88, 104]}\n"),
     (), "G1", "inside_prop", "stands in bin"),
    ("G1-on-the-road", _seed("  ben: {from: leo, at: [40, 128], mood: happy}\n", "  ben: {from: leo, at: [40, 128], mood: happy}\n  cy: {from: mira}\n"),
     (), "G1", "zebra_on_green", "on the road"),
    ("G1-two-on-one-spot", _seed("  ben: {from: leo, at: [40, 128], mood: happy}\n", "  ben: {from: leo, at: [40, 128], mood: happy}\n  cy: {from: mira, at: [40, 128]}\n"),
     (), "G1", "actors_overlap", "overlap (the same spot"),
    ("G1-step-after-leaving", _seed('  - {who: ana, do: say, text: "Morning!", to: ben, mood: happy}', '  - {who: ana, do: say, text: "Morning!", to: ben, mood: happy}\n  - {who: ben, do: exit, to: left}\n  - {who: ben, do: wave, after: prev}'),
     (), "G1", "route_and_timing", "after leaving"),
    ("G2-face-hidden-in-a-shot", _seed("  ana: {from: ada, at: bench.front, facing: [40, 128], mood: happy}", "  ana: {from: ada}",
                                       _seed("  - {who: ben, do: walk, to: ana}", "  - {who: ana, do: enter, from: left, to: stop.front}\n  - {who: ben, do: walk, to: ana}")),
     (), "G2", "shot_geometry", "face hidden"),
    ("G3-frowning-mood", OK, ("frown.js",), "G3", "brow_mood", "frowns on a happy face"),
    ("G3-tail-less-bubble", OK, ("notail.js",), "G3", "bubble_tail", "no tail and no name"),
    ("G3-washed-out-face-by-day", _seed("title: Gate", "title: Gate\nenv: {time: washout}", NEAR), ("washout.js",), "G3", "face_contrast", "contrast"),
    ("G3-day-lit-night-room", _seed("env: {time: night}", "env: {time: badnight}", NIGHT), ("badnight.js",), "G3", "night_room_light", "lit like day"),
]


def test_the_clean_fixtures_pass_every_tier_and_leave_a_stamp(tmp_path):
    for text in (OK, NIGHT, NEAR):
        rep = _gate(_film(tmp_path, text))
        assert rep["ok"], rep["text"]
        assert _run_tiers(rep) == ["G0", "G1", "G2", "G3"], rep["text"]
    assert len(list(gate.STAMPS.glob("*.json"))) == 3


@pytest.mark.parametrize("sid,text,plugins,tier,check,words", SEEDS, ids=[s[0] for s in SEEDS])
def test_each_tier_catches_its_seeded_bad_film_and_stops_there(tmp_path, sid, text, plugins, tier, check, words):
    """The seeded mistake is reported by its tier's check, with its words; no tier after it runs; no stamp."""
    rep = _gate(_film(tmp_path, text, plugins))
    assert not rep["ok"] and rep["stopped"] == tier, rep["text"]
    last = rep["tiers"][-1]
    assert last["tier"] == tier and check in last["problems"], rep["text"]
    assert any(words in m for m in last["problems"][check]), last["problems"]
    order = ["G0", "G1", "G2", "G3"]
    assert _run_tiers(rep) == order[:order.index(tier) + 1], rep["text"]
    assert all(not t["problems"] for t in rep["tiers"][:-1]), rep["text"]
    assert not list(gate.STAMPS.glob("*.json"))


def test_the_gate_stops_at_the_first_failing_tier_when_several_fail(tmp_path):
    """A film with a lint mistake AND a walker in a prop AND a frowning face stops at G0; without the lint mistake it
    stops at G1, and the frown (G3) is never measured."""
    both = _seed("title: Gate", "titel: Gate", SEEDS[1][1])
    rep = _gate(_film(tmp_path, both, ("frown.js",)))
    assert rep["stopped"] == "G0" and _run_tiers(rep) == ["G0"], rep["text"]
    rep = _gate(_film(tmp_path, SEEDS[1][1], ("frown.js",)))
    assert rep["stopped"] == "G1" and _run_tiers(rep) == ["G0", "G1"], rep["text"]
    assert "G3 not run" in rep["text"] or "G2, G3 not run" in rep["text"], rep["text"]


def test_check_problems_sort_into_lint_simulation_and_shot():
    T = gate.tier_of
    assert T("f.yaml:3: titel: unknown key 'titel' (did you mean 'title')") == "lint"
    assert T("f.yaml:9: action[1].who: action[1]: 'bob' is not in the cast (cast: ana)") == "lint"
    assert T("f.yaml:9: action[2].to: action[2]: no place 'bench.frnt' (bench.front, ...)") == "lint"
    assert T("f.yaml:9: action: ben stands in bench at 0.0 s: send them to a place in front of it") == "sim"
    assert T("f.yaml:9: action: ana and ben overlap (the same spot: one passes through the other) at 3.3 s") == "sim"
    assert T("f.yaml:12: edits.cut[1]: edit cut[1]: turns 140 degrees in 0.3 s") == "shot"


# ---------- every check is a plugin ----------
NEW_CHECK = '''"""check: no_long_lines (a test's own check: a line of more than 3 words)."""
NAME = "no_long_lines"
KIND = "check"
TIER = "G1"
DOC = "a spoken line of more than 3 words"


def run(ctx):
    lines = ctx.plan_page().evaluate("() => window.__COMPILED.world.lines.map(l => l.text)")
    return [f"'{t}' is {len(t.split())} words" for t in lines if len(t.split()) > 3]
'''


def test_a_new_check_is_one_file_in_src_checks_and_joins_its_tier():
    """A file dropped in src/checks with a TIER is listed in that tier (after the listed ones) with no other edit; a
    file naming a new tier makes that tier; _tiers.yaml naming a check with no file is an error."""
    f, g = gate.CHECKS / "zz_test_check.py", gate.CHECKS / "zz_test_tier.py"
    try:
        f.write_text(NEW_CHECK.replace("no_long_lines", "zz_test_check"))
        g.write_text(NEW_CHECK.replace("no_long_lines", "zz_test_tier").replace('TIER = "G1"', 'TIER = "G9"'))
        rows = gate.tiers(gate.load_checks(fm))
        by = {r["tier"]: r["checks"] for r in rows}
        assert by["G1"][-1] == "zz_test_check" and by["G9"] == ["zz_test_tier"], by
        assert [r["tier"] for r in rows][:4] == ["G0", "G1", "G2", "G3"]
    finally:
        f.unlink(missing_ok=True)
        g.unlink(missing_ok=True)
    cs = gate.load_checks(fm)
    del cs["bubble_tail"]
    with pytest.raises(ValueError, match="bubble_tail"):
        gate.tiers(cs)


def test_a_films_own_check_plugin_runs_in_the_gate(tmp_path):
    """A film's .py plugin with KIND = "check" is one more check: its problem stops the gate at its tier."""
    (tmp_path / "long_lines.py").write_text(NEW_CHECK)
    f = _film(tmp_path, OK.replace("title: ", "plugins: [long_lines.py]\ntitle: ", 1))
    rep = _gate(f)
    assert rep["ok"], rep["text"]                                  # no line over 3 words
    (tmp_path / "short_lines.py").write_text(NEW_CHECK.replace("> 3", "> 2"))   # a new file (a plugin module is loaded once)
    rep = _gate(_film(tmp_path, OK.replace("title: ", "plugins: [short_lines.py]\ntitle: ", 1), name="film2.yaml"))
    assert rep["stopped"] == "G1" and "no_long_lines" in rep["tiers"][-1]["problems"], rep["text"]
    assert any("Shall we sit?" in m for m in rep["tiers"][-1]["problems"]["no_long_lines"]), rep["text"]


def test_picture_faults_come_from_the_frame_checks():
    """bin/film check's three picture faults are the frame tier's files, in order; FACE_COVER is face_hidden's own."""
    names = [c.NAME for c in gate.frame_checks(fm)]
    assert names == ["cut_by_frame_edge", "face_hidden", "steam_over_actor"], names
    assert gate.load_checks(fm)["face_hidden"].FACE_COVER == .3
    m = {"id": "rex", "edges": ["bottom", "left"], "hidden": .5, "shoulder": False, "tight": True, "person": False, "steam": .2}
    got = gate.picture_faults(fm, [m], subject=("rex",))
    assert got == ["rex cut by the bottom/left edge", "50% of rex's face hidden", "steam over 20% of rex"], got
    assert gate.picture_faults(fm, [dict(m, person=True)], subject=("rex",))[0] == "rex cut by the left edge"
    assert gate.picture_faults(fm, [m], faces_only=True) == []                       # the opening wide: people's faces only
    assert gate.picture_faults(fm, [dict(m, person=True)], faces_only=True) == ["50% of rex's face hidden"]
    assert gate.picture_faults(fm, [dict(m, shoulder=True)]) == []


# ---------- the render stamp ----------
def test_render_refuses_a_film_without_a_gate_pass_and_the_override_logs(tmp_path, capsys):
    f = _film(tmp_path, OK)
    out = tmp_path / "x.mp4"
    assert fm.main(["render", str(f), "--out", str(out)]) == 1
    err = capsys.readouterr().err
    assert "has not passed the gate" in err and "bin/film gate" in err, err
    assert not out.exists()
    film = fm.Film(f)
    gate.require(fm, film, "cut", "the owner asked for a draft")          # the override: no raise, one log line
    row = json.loads(gate.OVERRIDES.read_text().splitlines()[-1])
    assert row["reason"] == "the owner asked for a draft" and row["edit"] == "cut", row
    assert _gate(f)["ok"]
    gate.require(fm, fm.Film(f), "cut", None)                              # passed: no raise
    with pytest.raises(fm.FilmError):
        gate.require(fm, fm.Film(f), "cam:wide", None)                     # another edit: not gated yet
    f.write_text(OK.replace("Morning!", "Hello!"))                          # the film changed: the stamp no longer holds
    with pytest.raises(fm.FilmError):
        gate.require(fm, fm.Film(f), "cut", None)


def test_miras_letter_hand_cut_keeps_mira_whole_in_every_shot():
    """films/miras-letter.yaml's hand-written `cut`: no frame of it (every 0.25 s) cuts Mira by the frame or hides her
    face (the frame checks, measured at full size). Before: the `low` shot (4.6-7.0 s, e 44) cut her at the bottom
    edge from 4.75 to 6.75 s (the gate's G2, docs/gaps.md G3, R5-1)."""
    film = fm.Film(ROOT / "films" / "miras-letter.yaml")
    spec, _, _, _ = fm.check_film(film, measure=False)
    bad = []
    with fm.Page(fm.page_html(spec.get("title", "x"), fm.plugin_files(film.plugins), film.library, spec, True), (1920, 1080)) as p:
        t = 0.0
        while t <= film.duration:
            f = fm.picture_faults(p.pg, "cut", t)
            if f:
                bad.append((t, f))
            t = round(t + .25, 2)
    assert not bad, bad


def test_card_false_means_no_title_card(tmp_path):
    """`card: false` turns the title card off: the compiled spec keeps false (not the text 'false') and the page draws
    no card. Before: the schema coercion kept the YAML's written word, so a card reading "false" showed (gaps G4)."""
    f = _film(tmp_path, OK.replace("title: Gate", "title: Gate\ncard: false", 1))
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert spec.get("card") is False, spec.get("card")
    with fm.Page(fm.page_html(spec.get("title", "x"), fm.plugin_files(film.plugins), film.library, spec, True), (480, 270)) as p:
        p.pg.evaluate("() => window.__seek('cut', .5)")
        card = p.pg.evaluate("() => { const c = document.getElementById('card'); return [c.textContent, +getComputedStyle(c).opacity]; }")
    assert card[0] != "false" and card[1] == 0, card


def _street_corner_on(tmp_path, cam):
    """street-corner with its cut replaced by one fixed camera (the automatic cut's camera at that moment, pinned, so the
    test does not move when the edit's choices do)."""
    text = (ROOT / "films" / "street-corner.yaml").read_text()
    text = text.replace("cameras:\n", "cameras:\n  pm: " + cam + "\n", 1).replace("  cut: {auto: true, seed: 1}", "  cut: [[0, pm]]", 1)
    assert "cut: [[0, pm]]" in text
    f = tmp_path / "street-corner.yaml"
    f.write_text(text)
    return f


def test_a_happy_talking_mouth_near_profile_reads_corners_up(tmp_path):
    """(R5-5) street-corner 11.2-11.6 s, the automatic cut's medium on Priya (yaw 35, pitch 16): the gate's brow_mood read
    her happy talking mouth, seen near profile, as corners down (-0.012 at 11.2 s, -0.031 at 11.6 s), though they are drawn
    up. The measure took the ring's leftmost and rightmost points on screen as its corners; near profile the ring is
    foreshortened and those are points above or below the corners. The corners are the ring's points at 0 and 180 degrees."""
    f = _street_corner_on(tmp_path, "{keys: [{t: 0, yaw: 35, pitch: 16, c: [66.68, 181.13, 24.05], e: 55.55}]}")
    ctx = gate.Ctx(fm, f, "cut")
    try:
        got = {t: [x["m"]["mouth"] for x in ctx.taps(t) if x["who"] == "priya"] for t in (11.2, 11.4, 11.6, 11.8, 12.0)}
    finally:
        ctx.close()
    assert all(v and v[0] is not None for v in got.values()), got
    assert all(v[0] >= gate.measure.MOUTH_MIN for v in got.values()), got


def test_skin_warmth_measures_skin_not_a_cap_in_the_face_box(tmp_path):
    """(R5-5) street-corner 4.9 s, the automatic cut's follow on Priya (yaw 48.5, pitch 36): skin_warmth read her skin as
    hue -84 (published #c68a5e, hue 61) because her blue cap's brim filled the lower half of her face box, seen from above.
    A pixel of another clear colour (chroma 15 or more, hue 60 degrees or more off the skin's) is not skin; grey and
    washed-out pixels stay in, so skin that lost its colour (H13) is still measured."""
    f = _street_corner_on(tmp_path, "{keys: [{t: 0, yaw: 48.5, pitch: 36, c: [47.47, 157.55, 18.22], e: 47.3}]}")
    ctx = gate.Ctx(fm, f, "cut")
    try:
        ctx.keyframes = lambda: [4.87]
        assert "priya" in {x["id"] for x, _ in ctx.face_crops(4.87, solo=True)}
        probs = gate.load_checks(fm)["skin_warmth"].run(ctx)
    finally:
        ctx.close()
    assert probs == [], probs


def test_skin_warmth_measures_skin_not_a_beard():
    """(docs/gaps.md E16e) demo-cams 6.7 s, the pinned over-the-shoulder close shot on Sam (230 px face): skin_warmth read
    his brown beard (drawn in the hair colour over the jaw and chin) as his skin, L31 against #dca47e's L72. A pixel nearer
    the beard's colour than the skin's is not skin; washed-out or grey skin is still measured (H13)."""
    ctx = gate.Ctx(fm, ROOT / "films" / "demo-cams.yaml", "cut")
    try:
        ctx.keyframes = lambda: [6.71]
        assert "sam" in {x["id"] for x, _ in ctx.face_crops(6.71, solo=True)}
        probs = gate.load_checks(fm)["skin_warmth"].run(ctx)
    finally:
        ctx.close()
    assert probs == [], probs


def test_a_hand_edit_shot_is_framed_on_its_camera_s_subject():
    """(cams2) A hand edit's shot had no subject, so the frame-edge rule let nobody run off the bottom of a close or medium
    shot, as the automatic edit lets its subject: demo-cams' hand over-the-shoulder shot on Sam (frames .6-1.02: his legs
    are left out by design) was refused for "sam cut by the bottom edge". A hand shot's subject is its camera's who:
    (not an over-the-shoulder's shoulder), at: and look: actors; anyone else is still judged in full."""
    ctx = gate.Ctx(fm, ROOT / "films" / "demo-cams.yaml", "hand")
    try:
        shots = {s["camera"]: s for s in ctx.shots()}
        assert shots["sam_ots"]["subject"] == ("sam",), shots["sam_ots"]
        blend = next(s for c, s in shots.items() if c.startswith("blend_"))     # the blend from the glide (look: mira) into her MCU
        assert blend["subject"] == ("mira",) and shots["wide"]["subject"] == () and shots["rex_low"]["subject"] == ("rex",), shots
        s = shots["sam_ots"]
        t = (s["t0"] + s["t1"]) / 2
        m = fm.measure_frame(ctx.full_page(), "hand", t)
        assert any(x["id"] == "sam" and "bottom" in x["edges"] for x in m), m      # his legs run off the bottom
        assert not any("sam cut" in f for f in fm.picture_faults(ctx.full_page(), "hand", t, s["subject"]))
        assert any("sam cut" in f for f in fm.picture_faults(ctx.full_page(), "hand", t, ("mira",)))   # not the subject: judged
    finally:
        ctx.close()


CLIMB = """PM.define('action', 'climb', { doc: 'a test action whose plan fails in the simulation',
  plan(){ throw Object.assign(new Error('needs a ladder that is not there'), { tier: 'sim' }); }, apply(){} });
"""


def test_a_problem_carries_its_tier_past_its_words(tmp_path):
    """(docs/gaps.md M6) a problem's tier is the one its raiser gave it ({path, msg, tier} on the page, Film.tiers), not a
    regex over its words: a planning failure that says 'needs' (a lint word) stops the gate at G1, not G0. Untagged
    problems still sort by their words and path (test_check_problems_sort_into_lint_simulation_and_shot)."""
    (tmp_path / "climb.js").write_text(CLIMB)
    text = OK.replace("  - {who: ben, do: walk, to: ana}\n", "  - {who: ben, do: walk, to: ana}\n  - {who: ana, do: climb}\n", 1)
    rep = _gate(_film(tmp_path, text.replace("title: ", "plugins: [climb.js]\ntitle: ", 1)))
    assert rep["stopped"] == "G1" and _run_tiers(rep) == ["G0", "G1"], rep["text"]
    assert "needs a ladder" in rep["text"], rep["text"]
    assert gate.tier_of("f.yaml:9: action[1]: climb: needs a ladder", {"f.yaml:9: action[1]: climb: needs a ladder": "sim"}) == "sim"


def test_every_page_problem_carries_its_tier(tmp_path):
    """(docs/gaps.md M6) the page's raisers name their tier: looks, life, the edit rows, blends, marks, cameras, the set and
    the cast (stage.js, src/looks, src/life, src/marks, src/cameras/_blend.js), so the gate never files them by their
    words. Each broken film's page problem reaches Film.tiers with its tier; untagged it was missing (regex fallback)."""
    cases = {
        "blend on the first row": (OK.replace("cut: [[0, wide]]", "cut: [[0, wide, {blend: 1}]]"), "the first row has none", "lint"),
        "a look palette key": (OK.replace("title: Gate", "title: Gate\nlook: {preset: storybook, palette: {nope: 1}}", 1), "look palette: no 'nope'", "lint"),
        "a life preset": (OK.replace("title: Gate", "title: Gate\nlife: {nope: 1}", 1), "no life 'nope'", "lint"),
        "an edit's camera": (OK.replace("cut: [[0, wide]]", "cut: [[0, nosuch]]"), "no camera 'nosuch'", "lint"),
    }
    for name, (text, words, tier) in cases.items():
        f = _film(tmp_path, text, name=name.replace(" ", "-").replace("'", "") + ".yaml")
        film = fm.Film(f)
        _, probs, _, _ = fm.check_film(film, measure=False)
        hit = [p for p in probs if words in p]
        assert hit, (name, probs)
        assert [film.tiers.get(p) for p in hit] == [tier] * len(hit), (name, hit, film.tiers)


# ---------- Z2h: staging checked by the rules at G1, before any camera search ----------
NO_CAMERA_RULE = """PM.define('rule', 'zz_no_camera_late', {
  doc: 'a test rule: every camera of a shot after the opening fails',
  judge(ctx){ return ctx.ts[0] > 1 ? ['zz no camera after 3 s'] : []; },
});
"""


def test_a_shot_no_camera_can_film_cleanly_fails_the_gate_at_g1(tmp_path, monkeypatch):
    """(Z2h) After staging, every shot of the automatic cut needs at least one candidate camera that passes every
    rule. A film whose own rule turns down every camera after the opening (so the edit settles for least-bad shots):
    not on the strict list (src/checks/no_clean_camera.yaml), the gate WARNs at G1, naming each shot and the rule, and
    goes on; on the list, it stops at G1 (G2 never runs). Without that rule no shot names it."""
    auto = OK.replace("  cut: [[0, wide]]", "  cut: {auto: true, seed: 1}")
    lst = tmp_path / "strict.yaml"
    lst.write_text("strict: [late]\n")
    monkeypatch.setenv("FILM_NO_CLEAN_CAMERA_LIST", str(lst))
    rep = _gate(_film(tmp_path, auto, name="clean.yaml"))
    g1 = next(t for t in rep["tiers"] if t["tier"] == "G1")
    assert not any("zz no camera" in m for m in g1["warnings"] + g1["problems"].get("no_clean_camera", [])), rep["text"]
    (tmp_path / "late.js").write_text(NO_CAMERA_RULE)
    late = auto.replace("title: ", "plugins: [late.js]\ntitle: ", 1)
    rep = _gate(_film(tmp_path, late, name="warned.yaml"))
    g1 = next(t for t in rep["tiers"] if t["tier"] == "G1")
    assert "no_clean_camera" not in g1["problems"] and rep["stopped"] != "G1", rep["text"]
    assert any("zz no camera" in m and "edit cut: shot " in m for m in g1["warnings"]), rep["text"]
    assert "WARN G1: [no_clean_camera]" in rep["text"], rep["text"]
    rep = _gate(_film(tmp_path, late, name="late.yaml"))
    assert rep["stopped"] == "G1" and _run_tiers(rep) == ["G0", "G1"], rep["text"]
    probs = next(t for t in rep["tiers"] if t["tier"] == "G1")["problems"]
    assert list(probs) == ["no_clean_camera"], probs
    assert all("edit cut: shot " in m for m in probs["no_clean_camera"]), probs
    assert any("zz no camera" in m for m in probs["no_clean_camera"]), probs


def test_the_strict_no_clean_camera_list_names_only_films_at_zero_least_bad():
    """(Z2h) A film on src/checks/no_clean_camera.yaml strict: is a film in films/ (a typo would silently warn)."""
    names = {p.stem for p in (ROOT / "films").glob("*.yaml")}
    strict = set((__import__("yaml").safe_load((ROOT / "src" / "checks" / "no_clean_camera.yaml").read_text()) or {})["strict"])
    assert strict <= names, strict - names


def test_brow_mood_reads_the_brow_on_the_screen_at_the_review_moments():
    """(fk3, round 9) Six frown lines passed brow_mood: their brows were level in the face's own frame (the only read)
    and lower at the inner end on the screen, and several were seen between the shots' keyframes. A fake gate context:
    one happy face, level in the face frame, inner end down on the screen, drawn only at 2.5 s (a review moment, not a
    keyframe). The check names it; a face whose screen read is level passes."""
    import types
    chk = gate.load_checks(fm)["brow_mood"]

    def ctx(screen):
        def taps(t):
            if abs(t - 2.5) > 1e-6:
                return []
            return [{"who": "mira", "kind": "happy", "mood": "happy", "m": {"brow": 0.0, "browScreen": screen, "mouth": .02, "n": 2}}]
        return types.SimpleNamespace(keyframes=lambda: [.25, 4.0, 7.75], shots=lambda: [{"t0": 0, "t1": 8}], taps=taps, measure=gate.measure)
    probs = chk.run(ctx(-.12))
    assert probs and "mira frowns on a happy face at 2.5 s" in probs[0] and "on the screen" in probs[0], probs
    assert chk.run(ctx(.05)) == []
