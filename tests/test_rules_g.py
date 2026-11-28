"""The rules from the full-size review of the f13feda example renders (docs/gaps.md G): each a plugin in src/rules/,
measured here on every bundled film's measured cut. A film that fails one is a strict xfail RS-<film>-G<n>
(tests/known/<film>.yaml), removed when its film is restaged."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_film import EXAMPLES, ROOT, auto_clip, cat, fm  # noqa: E402,F401

# A rule's world measure at one time of one shot, for whoever the shot's camera shows (bodyRect in the frame)
RULE_AT_JS = """([rule, cam, t, idiom]) => { const C = window.__COMPILED, W = C.world, film = PM.film, c = window.__film.camAt(cam, t);
  const seen = film.inView(c, vb => Object.keys(W.actors).filter(id => { const q = W.pose(id, t); if (q.off) return false;
    const r = film.bodyRect(W, id, t); return r[2] > vb[0] && r[0] < vb[0] + vb[2] && r[3] > vb[1] && r[1] < vb[1] + vb[3]; }));
  const k = C.cams[cam] || {}, hide = new Set(typeof k.hide === 'function' ? k.hide(t) : (k.hide || []));   // as drawn: a prop the camera hides is not there (cams2)
  return PM.get('rule', rule).at(W, t, PM.autoEdit.builtAt(t).filter(b => !hide.has(b.inst.id)), seen, c, rule === 'action_seen' ? idiom : undefined); }"""


def shots_faults(name: str, rule: str, cat, times=lambda s: (s["t0"] + .25, (s["t0"] + s["t1"]) / 2, s["t1"] - .25), need=2):
    """[(t0, camera, why)] for every shot of the measured cut where the rule finds the same fault at `need` of its times."""
    film = fm.Film(ROOT / "films" / f"{name}.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat)
    assert probs == [], probs
    bad = []
    with fm.Page(fm.page_html("rg", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        for s in ex[auto_clip(film, ex)]:                                      # the automatic edit, not a hand one (lane hand)
            if s.get("exact"):
                continue                                                       # RN12b: an exact: true pin's faults are accepted by the author
            ts = [t for t in times(s) if s["t0"] <= t < s["t1"]]
            hits: dict = {}
            for t in ts:
                for w in p.pg.evaluate(RULE_AT_JS, [rule, s["camera"], t, s.get("idiom")]):
                    hits[w] = hits.get(w, 0) + 1
            bad += [(round(s["t0"], 2), s["camera"], w) for w, n in hits.items() if n >= min(need, len(ts))]
    return bad


FILMS = [p.stem for p in EXAMPLES]


@pytest.mark.parametrize("name", FILMS)
def test_no_body_is_drawn_through_another_body_or_furniture(cat, name):
    """(review of f13feda, gap G2) tea-time 21.14 s, Nana's legs through the table's near leg; demo-worlds 5.46 s, her
    hand sunk into the counter; street-corner 8.57 s, Priya pressed into Sam and Rex's snout in the bench; demo-street
    14.07 s, Sam's knees through the bench. In every shot of the measured cut, at two of its start, middle and end, no
    two bodies in frame overlap (footprints shrunk to 70%), and no joint of a person in frame is more than 0.04 of their
    height inside a bench, table, chair, counter, planter, mailbox (a hand 0.012; the seat they sit on keeps hip and
    thighs)."""
    bad = shots_faults(name, "interpenetration", cat)
    assert bad == [], bad[:8]


@pytest.mark.parametrize("name", FILMS)
def test_a_named_action_is_seen_and_happens(cat, name):
    """(review of f13feda, gap G7) street-corner 20.67 s, "Priya sits": nobody sits; tea-time 9.67-14.17 s, the put
    happens off frame; demo-life 17.33 s, Mira's keys off the picture. In every shot of the measured cut, at its start,
    middle and end, an action under way (jump, sit, put, take, give, keys; or a line naming one, or rain) shows its actor
    (half their body in frame) and the thing acted on (half its screen box), and the action happens (a sit is seated, a
    jump leaves the ground, rain is falling)."""
    bad = shots_faults(name, "action_seen", cat, need=1)
    assert bad == [], bad[:8]


@pytest.mark.parametrize("name", FILMS)
def test_a_frame_is_never_mostly_empty_ground(cat, name):
    """(review of f13feda, gap G4) demo-chars 13.2 s, half the frame empty dusk ground; demo-street 12.37 s, 60% empty
    paving; street-corner 22.37 s, 70%. In every shot of the measured cut, at two of its start, middle and end, at most
    40% of a 32 x 18 grid over the frame is empty ground: the set's ground, on no actor's body box and no standing piece of a
    prop (sky, backdrop and walls are not ground; bar calibrated on every shot of every film, docs/gaps.md G4)."""
    bad = shots_faults(name, "empty_frame", cat)
    assert bad == [], bad[:8]


@pytest.mark.parametrize("name", FILMS)
def test_no_head_or_major_prop_is_cut_by_the_frame_edge(cat, name):
    """(review of f13feda, gap G5) demo-cams 6.86 s, Mira's head cropped in the corner and a bench slab cutting in;
    demo-life 17.33 s, the tree trunk cut by the right edge; miras-letter 7.4 s, the roof by the left edge. In every
    shot of the measured cut but the opening wide, at two of its start, middle and end, no head is 15-85% inside the
    frame, and no major prop (at least 4% of the frame) is 20-80% inside it across the left, right or bottom edge."""
    bad = shots_faults(name, "edge_crop", cat)
    assert bad == [], bad[:8]


def test_a_least_bad_shot_takes_a_style_fault_over_a_review_picture_fault(cat):
    """(rs3, docs/gaps.md RS) When nothing passes every rule (the empty-ground rule G4 turns down nearly every camera),
    the edit's least-bad pick weighed every rule plugin's fault as 1, the same as empty ground: tea-time's cut took shots
    with a stove, chair and bin cut by the frame edge (4.78, 9.67, 15.97, 18.33 s) and the chair of Nana's sit off frame
    (18.33 s). A rule plugin's `weight` (6 for the review's picture rules) counts in the least-bad score, and the review
    rules judge a shot at the moments their tests measure (start + 0.25, end - 0.25) as well as the edit's own: in
    tea-time's cut (not measured: 45 s) no shot has a major prop cut by the frame edge or a named action off frame."""
    film = fm.Film(ROOT / "films" / "tea-time.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    bad = []
    with fm.Page(fm.page_html("lb", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        for rule, need in (("edge_crop", 2), ("action_seen", 1)):
            for s in ex["cut"]:
                ts = [t for t in (s["t0"] + .25, (s["t0"] + s["t1"]) / 2, s["t1"] - .25) if s["t0"] <= t < s["t1"]]
                hits: dict = {}
                for t in ts:
                    for w in p.pg.evaluate(RULE_AT_JS, [rule, s["camera"], t, s.get("idiom")]):
                        hits[w] = hits.get(w, 0) + 1
                bad += [(round(s["t0"], 2), s["camera"], w) for w, n in hits.items() if n >= min(need, len(ts))]
    assert bad == [], bad[:8]


LAST_JS = """([cam, t, who]) => { const W = window.__COMPILED.world; return PM.get('rule', 'last_shot_medium').at(W, t, null, null, window.__film.camAt(cam, t), who); }"""


@pytest.mark.parametrize("name", FILMS)
def test_the_last_shot_keeps_its_subject_at_a_medium(cat, name):
    """(review of f13feda, gap G9a) miras-letter 17.67 s: the last shot pulled back to the wide, Mira and her letter
    tiny for the last 2 s. The measured cut's last shot, at its middle and end, holds its subject with a body at least
    40% of the frame height or a face at least 6% of it."""
    film = fm.Film(ROOT / "films" / f"{name}.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat)
    assert probs == [], probs
    s = ex[auto_clip(film, ex)][-1]                                            # the automatic edit, not a hand one (lane hand)
    who = (s.get("subject") or "").split(" + ")[0] or None
    with fm.Page(fm.page_html("ls", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        bad = [w for t in ((s["t0"] + s["t1"]) / 2, s["t1"] - .25) for w in p.pg.evaluate(LAST_JS, [s["camera"], t, who])]
    assert len(bad) < 2, (s["t0"], s["camera"], bad)


MAILBOX_RIM_JS = """() => { const W = window.__COMPILED.world, inst = W.props.box, st = {door: 1, flag: 1, letter: 0}, out = [];
  const NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg'); document.body.appendChild(svg);
  for (let yaw = 0; yaw < 360; yaw += 15){ const c = {yaw, pitch: 20, c: [inst.at ? inst.at[0] : 0, 0], e: 60};
    const r = PM.film.inView(window.__film.camAt(Object.keys(window.__COMPILED.cams)[0], 0) && Object.assign({}, window.__film.camAt(Object.keys(window.__COMPILED.cams)[0], 0), {yaw, pitch: 20}), () => {
      const b = inst.build(st, {base: W.base, view: {yaw, pitch: 20}, t: 0}), a = inst.anchors(st), L = a.letter, D = a.door, T = a.top;
      const pt = [0, 1, 2].map(k => L[k] - 1.1125 * (D[k] - L[k]) - .5375 * (T[k] - L[k]));   // the front's rim just over the hinge (u 7, w z0 + 0.45)
      const pc = [0, 1, 2].map(k => L[k] + .5 * (D[k] - L[k]));                              // the opening's middle
      return {svg: b.parts.map(p => p.svg || p.s || '').join(''), rim: P(...pt), mid: P(...pc)}; });
    svg.innerHTML = r.svg; const els = [...svg.querySelectorAll('path,polygon,ellipse,circle')].filter(e => (e.getAttribute('fill') || 'none') !== 'none').reverse();   // ink strokes are not paint
    const top = q => { const p = svg.createSVGPoint(); p.x = q[0]; p.y = q[1]; const e = els.find(e => e.isPointInFill && e.isPointInFill(p)); return e ? (e.getAttribute('fill') || '') : null; };
    const mid = top(r.mid); if (mid !== '#2a2420') continue;                                     // the opening is not seen from here
    out.push([yaw, top(r.rim)]); }
  svg.remove(); return out; }"""


def test_an_open_mailbox_seen_from_the_front_has_its_front_rim_drawn(tmp_path, cat):
    """(review of f13feda, gap G9b) miras-letter 12.5 s: the mailbox opened toward the camera read as a black disc in a
    ring of grass, the open door hanging below it detached: the front's rim round the opening was never drawn. From
    every side the opening is seen (pitch 20, every 15 degrees), the front just over the door's hinge is painted (not
    see-through) and not the opening's dark."""
    from test_film import CHARS_CAST, _film_page
    text = CHARS_CAST % ("", "") + "props:\n  - {id: box, type: mailbox, at: [160, 120]}\n"
    film, spec, probs, _, _ = _film_page(tmp_path, cat, text)
    assert probs == [], probs
    with fm.Page(fm.page_html("mb", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        rows = p.pg.evaluate(MAILBOX_RIM_JS)
    assert rows, "the opening was never seen"
    bad = [r for r in rows if r[1] in (None, "", "none", "#2a2420")]
    assert bad == [], (bad, rows)


AT_T_JS = """([rule, t, slab]) => { const W = window.__COMPILED.world;
  const built = Object.values(W.props).map(inst => ({inst, parts: (PM.film.placedBuild(W, W.at(t), inst, {base: W.base, view: {yaw: 30, pitch: 30}, t}) || {parts: []}).parts}));
  if (slab){ const q = W.pose('mira', t); built.push({inst: {id: 'slab', type: 'bench'}, parts: [{box: [[q.x - 3, q.y - 3, W.base], [q.x + 3, q.y + 3, W.base + 12]]}]}); }   // a bench drawn through her legs
  return PM.get('rule', rule).at(W, t, built, null, null); }"""


@pytest.mark.parametrize("where, want", [("ada: {from: ada, at: [92, 80]}", "drawn through each other"),
                                         ("ada: {from: ada, at: [160, 80]}", "inside the bench")])
def test_the_interpenetration_rule_sees_a_body_through_a_body_or_a_bench(tmp_path, cat, where, want):
    """(gap G2) the rule itself, on made cases: two people standing on one spot; a bench's slab drawn through a person's legs."""
    from test_film import _film_page
    text = "title: Through\nset: garden\ncast:\n  mira: {from: mira, at: [90, 80]}\n  " + where.split("\n")[0] + "\naction:\n  - {who: mira, do: wave, dur: 1}\n" + "\n".join(where.split("\n")[1:]) + "\n"
    film, spec, probs, _, _ = _film_page(tmp_path, cat, text)
    with fm.Page(fm.page_html("ip", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        got = p.pg.evaluate(AT_T_JS, ["interpenetration", .5, want == "inside the bench"])
    assert any(want in w for w in got), (got, probs)


# The rules themselves on made cases (gaps G4, G5, G7, G9a): the per-film tests above fail on films that are still to be
# restaged, so turning a rule off could only make them pass; these fail when the rule is off (mutations G4a-G9a).
MADE = """title: Made
set: garden
cast:
  mira: {from: mira, at: [%s]}
  ada: {from: ada, at: [%s]}
props:
  - {id: b1, type: bench, at: [105, 100]}
action:
%s
"""
RULE_CAMS_JS = """([rule, cams, extra, nosit]) => { const W = window.__COMPILED.world;
  if (nosit){ const p0 = W.pose.bind(W); W.pose = (id, t) => { const q = p0(id, t); return id === nosit ? Object.assign({}, q, {sit: 0}) : q; }; }
  const sit = W.steps.find(s => s.r && s.r.do === 'sit'), t = sit ? (sit.start + sit.end) / 2 : .5;
  return cams.map(c => { const built = Object.values(W.props).map(inst => ({inst, parts: (PM.film.placedBuild(W, W.at(t), inst, {base: W.base, view: {yaw: c.yaw, pitch: c.pitch}, t}) || {parts: []}).parts}));
    const r = PM.get('rule', rule); return {at: r.at(W, t, built, null, c, extra), share: r.share ? r.share(W, t, built, c) : null}; }); }"""
BARE = {"yaw": 210, "pitch": 60, "c": [20, 20, 0], "e": 10}          # on bare ground in the garden's corner
CLOSE = {"yaw": 210, "pitch": 20, "c": [105, 82, 15], "e": 25}       # the two of them and the bench, close
WIDE = {"yaw": 210, "pitch": 32, "c": [91, 98, 25], "e": 126.5}      # the made film's own master wide


def _rule_on_cams(tmp_path, cat, rule, cams, extra=None, nosit=None, mira="90, 80", ada="120, 80",
                  action="  - {who: mira, do: wave, dur: 1}"):
    from test_film import _film_page
    film, spec, probs, _, _ = _film_page(tmp_path, cat, MADE % (mira, ada, action))
    assert probs == [], probs
    with fm.Page(fm.page_html("rc", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        return p.pg.evaluate(RULE_CAMS_JS, [rule, cams, extra, nosit])


def test_the_empty_frame_rule_sees_bare_ground_and_passes_a_full_frame(tmp_path, cat):
    """(gap G4) bare ground fills the frame (share 1.0): a fault at any bar; two people and a bench close (share under
    0.15): none. Wide enough apart that the rule's bar (0.5 now) may move anywhere from 0.3 to 0.95."""
    bare, close = _rule_on_cams(tmp_path, cat, "empty_frame", [BARE, CLOSE])
    assert bare["share"] > .95 and bare["at"], bare
    assert close["share"] < .15 and close["at"] == [], close


@pytest.mark.parametrize("cam, want", [(dict(CLOSE, c=[88, 80, 15]), "mira's head cut by the frame edge"),
                                       (dict(CLOSE, c=[136, 80, 15]), "the bench b1 cut by the frame edge")],
                         ids=["head", "prop"])
def test_the_edge_crop_rule_sees_a_cut_head_or_prop_and_passes_them_framed(tmp_path, cat, cam, want):
    """(gap G5) the same close camera slid left puts Mira's head half out of the frame; slid right, the bench; centred,
    neither is cut."""
    bad, good = _rule_on_cams(tmp_path, cat, "edge_crop", [cam, CLOSE])
    assert want in bad["at"], bad
    assert good["at"] == [], good


SIT = "  - {who: mira, do: sit, on: b1.seat_l}\n  - {who: ada, do: wave, dur: 1, after: prev}"
ON_BENCH = {"yaw": 210, "pitch": 32, "c": [105, 95, 10], "e": 50}


def test_the_action_seen_rule_sees_a_sit_out_of_frame(tmp_path, cat):
    """(gap G7) Mira sits on the bench: a camera on bare ground has her and the bench out of frame; one on the bench
    has neither fault."""
    away, here = _rule_on_cams(tmp_path, cat, "action_seen", [BARE, ON_BENCH], mira="100, 90", ada="130, 80", action=SIT)
    assert "mira does sit out of frame" in away["at"], away
    assert here["at"] == [], here


def test_the_action_seen_rule_sees_a_sit_that_never_happens(tmp_path, cat):
    """(gap G7) the same sit in a world whose pose never seats her ("Priya sits" and she stands) is a fault; seated, none."""
    stood, = _rule_on_cams(tmp_path, cat, "action_seen", [ON_BENCH], nosit="mira", mira="100, 90", ada="130, 80", action=SIT)
    (tmp_path / "b").mkdir()
    sat, = _rule_on_cams(tmp_path / "b", cat, "action_seen", [ON_BENCH], mira="100, 90", ada="130, 80", action=SIT)
    assert any("mira's sit" in w and "never happens" in w for w in stood["at"]), stood
    assert sat["at"] == [], sat


def test_the_last_shot_rule_sees_a_tiny_subject_and_passes_a_medium(tmp_path, cat):
    """(gap G9a) as a last shot, the master wide holds Mira far below a medium; the close two-shot keeps her at one."""
    wide, close = _rule_on_cams(tmp_path, cat, "last_shot_medium", [WIDE, CLOSE], extra="mira")
    assert wide["at"] and "below a medium" in wide["at"][0], wide
    assert close["at"] == [], close


BRIM_JS = """([id, t, pitch]) => { const W = window.__COMPILED.world, yaw = PM.film.faceDir(W, id, t) * 180 / Math.PI;
  return PM.film.faceShare(W, id, t, {yaw, pitch, c: [0, 0], e: 40}); }"""


def test_a_cap_s_brim_hides_the_face_from_a_high_lens(cat):
    """(rs3, street-corner 5.5-8.4 s) the measured cut's two-shot of Priya, 38 degrees up and square to her face, showed
    only the top of her cap: the face share (cos pitch x cos turn) read 0.79, so every face rule passed. A worn part with
    `hidesFaceAbove` (the cap: 30 degrees) makes the share 0 from a lens higher than that over the face's way; Sam (no
    cap) and Priya from a level lens keep theirs."""
    film = fm.Film(ROOT / "films" / "street-corner.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    with fm.Page(fm.page_html("br", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        got = {(who, pitch): p.pg.evaluate(BRIM_JS, [who, 7.0, pitch]) for who in ("priya", "sam") for pitch in (10, 38)}
    assert got[("priya", 38)] <= 0, got
    assert got[("priya", 10)] > .9 and got[("sam", 38)] > .7 and got[("sam", 10)] > .9, got


SKY = {"yaw": 210, "pitch": 4, "c": [105, 82, 70], "e": 40}          # looking level over the garden, above the people: sky


def test_the_empty_frame_rule_counts_only_ground_never_sky_or_walls(tmp_path, cat):
    """(gap G4 calibration) the rule is about empty GROUND: a frame of sky (or a room's walls, demo-worlds 2.4-9.7 s
    measured 0.76-0.78 empty before) is not empty ground. Counting every cell on no body and no prop flagged every
    opening wide of the 9 films (0.64-0.83); counting the set's ground only, they measure 0.14-0.33."""
    sky, bare = _rule_on_cams(tmp_path, cat, "empty_frame", [SKY, BARE])
    assert sky["share"] < .2 and sky["at"] == [], sky
    assert bare["share"] > .95, bare


BACK_JS = """([behind]) => { const W = window.__COMPILED.world, t = .5, q = W.pose('ada', t);
  const yaw = PM.film.faceDir(W, 'ada', t) * 180 / Math.PI + (behind ? 180 : 0), z = W.pos('ada', t, .9)[2];
  const c = {yaw, pitch: 10, c: [q.x, q.y, z - W.base], e: 10};
  const built = Object.values(W.props).map(inst => ({inst, parts: (PM.film.placedBuild(W, W.at(t), inst, {base: W.base, view: {yaw, pitch: 10}, t}) || {parts: []}).parts}));
  return PM.get('rule', 'back_of_head').at(W, t, built, null, c); }"""


def test_the_back_of_head_rule_is_measured_on_one_camera_at_one_time(tmp_path, cat):
    """(calib, docs/gaps.md "Calibration") back_of_head had no world measure (`at`), so preqa's label_verdicts and
    rule_verdicts could not ask it at a labelled time: it caught 0 of 10 labelled backs of heads whatever it computed.
    A close camera behind Ada (her head fills the frame) is a fault; the same camera turned to her face is not."""
    from test_film import _film_page
    film, spec, probs, _, _ = _film_page(tmp_path, cat, MADE % ("90, 80", "120, 80", "  - {who: mira, do: wave, dur: 1}"))
    assert probs == [], probs
    with fm.Page(fm.page_html("bh", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        behind, front = p.pg.evaluate(BACK_JS, [True]), p.pg.evaluate(BACK_JS, [False])
    assert any("back of ada's head" in w for w in behind), behind
    assert front == [], front


THROUGH_JS = """([slab]) => { const W = window.__COMPILED.world, t = .5, q = W.pose('mira', t), an = W.actors.mira.ch.anchors(q, {base: W.base});
  // a thin post (2 x 2, full height) where the bone runs, off every joint: between elbow and hand, or between knee and ankle
  const a = slab === 'arm' ? an.elbow_r : an.knee_l, b = slab === 'arm' ? an.hand_r : an.foot_l, m = [0, 1, 2].map(k => (a[k] + b[k]) / 2);
  const w = .06 * W.actors.mira.H, h = .2 * Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);   // wide enough to be deep inside, short enough to miss both joints
  const built = [{inst: {id: 'post', type: 'chair', def: {furniture: true}}, parts: [{box: [[m[0] - w, m[1] - w, m[2] - h], [m[0] + w, m[1] + w, m[2] + h]]}]}];
  return {got: PM.get('rule', 'interpenetration').at(W, t, built, ['mira']), has: !!(an.elbow_r && an.knee_l)}; }"""


@pytest.mark.parametrize("slab", ["arm", "shin"])
def test_the_interpenetration_rule_sees_a_limb_through_a_post_between_its_joints(tmp_path, cat, slab):
    """(calib) demo-worlds 11.78 s (her arm through the chair post), tea-time 22.84 s (the chair-back post through her
    arm), demo-street 14.07 s (knees through the bench): the rule judged joints only (head, chest, hip, hands, ankles,
    and a knee at the hip-ankle midpoint), so a thin post crossing a forearm or a shin between joints was never inside
    any of them. A chair piece around the bone's middle, wide enough and short enough to miss both joints: a fault. Now every bone is sampled at a quarter, half and three quarters, from the kind's real knees and elbows."""
    from test_film import _film_page
    film, spec, probs, _, _ = _film_page(tmp_path, cat, MADE % ("90, 80", "160, 80", "  - {who: mira, do: wave, dur: 1}"))
    assert probs == [], probs
    with fm.Page(fm.page_html("lp", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        r = p.pg.evaluate(THROUGH_JS, [slab])
    assert r["has"], "the human kind gives no elbow/knee anchors"
    assert any("inside the chair post" in w for w in r["got"]), r


def test_the_action_seen_rule_sees_an_action_too_small_to_read(tmp_path, cat):
    """(calib, docs/gaps.md "Calibration") street-corner 22.37 s at f13feda: "Sam sits" played on a high wide, Sam
    0.19-0.22 of the frame's height, and the rule passed it (he was in frame). Mira's sit on the made film's master wide
    (far under 0.28 of the height) is a fault; the same wide as the opening establishing shot is not judged for size; the
    camera on the bench passes."""
    wide, here = _rule_on_cams(tmp_path, cat, "action_seen", [WIDE, ON_BENCH], mira="100, 90", ada="130, 80", action=SIT)
    (tmp_path / "b").mkdir()
    opener, = _rule_on_cams(tmp_path / "b", cat, "action_seen", [WIDE], extra="establish", mira="100, 90", ada="130, 80", action=SIT)
    assert any("too small to read" in w for w in wide["at"]), wide
    assert not any("too small" in w for w in opener["at"]), opener
    assert here["at"] == [], here


BACK_SMALL_JS = """([subject]) => { const W = window.__COMPILED.world, t = .5, q = W.pose('ada', t), m = W.pose('mira', t);
  const yaw = PM.film.faceDir(W, 'ada', t) * 180 / Math.PI + 180;
  const c = {yaw, pitch: 30, c: [(q.x + m.x) / 2, (q.y + m.y) / 2, 15], e: 60};   // a two-shot from behind Ada: her head well under 15% of the frame
  return PM.get('rule', 'back_of_head').at(W, t, [], null, c, null, [], subject); }"""


def test_the_back_of_head_rule_sees_a_small_back_of_the_shot_s_subject(tmp_path, cat):
    """(calib) demo-cams 2.8 s at f13feda: the reviewer flagged Sam's back in a two-shot, his head 0.4% of the frame
    (face share 0.06 from a lens 31 degrees up); the rule only failed a back filling 15% of the frame or dwarfing the
    speaker. Now a main person (head at least half the biggest) with a face share under 0.1 is a fault when they are the
    shot's subject (anyone, while a line is said). Ada from behind as the subject: a fault; not the subject, no line:
    passed."""
    from test_film import _film_page
    film, spec, probs, _, _ = _film_page(tmp_path, cat, MADE % ("90, 80", "110, 80", "  - {who: mira, do: wave, dur: 1}"))
    assert probs == [], probs
    with fm.Page(fm.page_html("bs", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        subj, other = p.pg.evaluate(BACK_SMALL_JS, [["ada"]]), p.pg.evaluate(BACK_SMALL_JS, [[]])
    assert any("back of ada's head" in w and "face share" in w for w in subj), subj
    assert other == [], other


ROOMS_JS = """([cams, opts]) => { const W = window.__COMPILED.world, t = .5, R = PM.get('rule', 'empty_frame');
  return cams.map(c => { const built = Object.values(W.props).map(inst => ({inst, parts: (PM.film.placedBuild(W, W.at(t), inst, {base: W.base, view: {yaw: c.yaw, pitch: c.pitch}, t}) || {parts: []}).parts}));
    return {shares: R.shares(W, t, built, c, opts), share: R.share(W, t, built, c), at: R.at(W, t, built, null, c)}; }); }"""
MEDIUM = {"yaw": 210, "pitch": 70, "c": [90, 80, 5], "e": 30}        # Mira alone, a high medium: grass round her (demo-life 11.5 s)
FAR = {"yaw": 210, "pitch": 70, "c": [90, 80, 10], "e": 70}         # a high wide on the grass: Mira small in it


def test_the_empty_frame_rule_counts_room_round_a_person_as_framing(tmp_path, cat):
    """(cal2, round-10 labels) ground right round the person a shot is about is the space the shot frames them in, not
    an empty frame: the reviewer passed park-day's medium of Nana by the bench (15.5 s, 0.45 of the frame bare grass round
    her) and demo-life's medium of Leo's jump (0.45-0.48), and flagged demo-street's high wide with both people ~6% of
    the frame's height. Ground within half a person's drawn height of their body box counts as room: the medium drops
    under the bar, a far wide with tiny people stays over it."""
    from test_film import _film_page
    film, spec, probs, _, _ = _film_page(tmp_path, cat, MADE % ("90, 80", "160, 60", "  - {who: mira, do: wave, dur: 1}"))
    assert probs == [], probs
    with fm.Page(fm.page_html("rm", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        med, far = p.pg.evaluate(ROOMS_JS, [[MEDIUM, FAR], [[0, 0]]])
    assert med["shares"][0] > .4 and med["share"] < .37 and med["at"] == [], med      # without room: over the bar (0.43 -> 0.34)
    assert far["share"] > .5 and far["at"], far                                       # 0.58 -> 0.55


def test_preqa_asks_back_of_head_about_the_shot_s_subject_outside_a_line(tmp_path, cat):
    """(cal2, round-10 labels) preqa's rule_verdicts / label_verdicts called back_of_head's `at` with no subject, so it
    judged only someone saying a line, while the edit judges the shot's subject at any time: miras-letter 9.5 s (Mira
    reaching the box with her back to us, no line) was never asked. A camera behind Ada while Mira waves (no line): with
    Ada the shot's subject it is a back of her head; with nobody's subject it is not."""
    sys.path.insert(0, str(ROOT / "tools" / "preqa"))
    import rule_verdicts as RV
    from test_film import _film_page
    film, spec, probs, _, _ = _film_page(tmp_path, cat, MADE % ("90, 80", "120, 80", "  - {who: mira, do: wave, dur: 1}"))
    assert probs == [], probs
    js = """([at]) => { const W = window.__COMPILED.world, q = W.pose('ada', .5), yaw = PM.film.faceDir(W, 'ada', .5) * 180 / Math.PI + 180;
      window.__film.camAt = () => ({yaw, pitch: 10, c: [q.x, q.y, W.pos('ada', .5, .9)[2] - W.base], e: 40});
      return [(""" + RV.AT_JS + """)(['back_of_head', 'x', .5, 'ada', 'medium']), (""" + RV.AT_JS + """)(['back_of_head', 'x', .5, null, 'medium'])]; }"""
    with fm.Page(fm.page_html("bs", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        subj, none = p.pg.evaluate(js, [0])
    assert any("back of ada's head" in w for w in subj["why"]), subj
    assert none["why"] == [], none
