"""The measures tools/preqa/_calibrate.py scores (one number per labelled frame, bigger = worse; None = not judged).
Rule rows read _calib_probe.py's rows ({now: ..., rev: ...}: today's cut camera / the camera the reviewer saw); judge
rows read _judge_probe.py's rows (today's cut)."""
from __future__ import annotations

import os

CAM = os.environ.get("CALIB_CAM", "rev")       # which camera the rule rows are judged on


def _row(r):
    if not r:
        return None
    x = r.get(CAM) or r.get("now")
    return None if not x or x.get("missing") else x


def back_old(r, film, t, angle=110):
    """the rule as it was: worst of fill/.15, big/2, cover/.33 over the backs of heads (face turned past `angle`)."""
    x = _row(r)
    if x is None or r.get("_idiom") == "establish":
        return None
    v = 0.
    for h in x["heads"]:
        if not h["face"] or h["id"] == x.get("who") or h["angle"] <= angle or h["fill"] is None:
            continue
        v = max(v, h["fill"] / .15, (h["big"] or 0) / 2, (h["cover"] or 0) / .33)
    return v


def listener(r, film, t):
    """G1b: the lowest face share of a person in frame (body over half in) who is not the speaker, negated (bigger =
    worse): the edit's LISTEN floor is 0.08, so a fault is -share > -0.08."""
    x = _row(r)
    if x is None:
        return None
    v = [-h["share"] for h in x["heads"] if h["face"] and h["id"] != x.get("who") and (h["body_in"] or 0) > .5]
    return max(v) if v else None


def _j(r):
    return None if not r or r.get("error") else r


def j_face(r, film, t):
    """judge_face_hidden: 1 - seen share of the least-seen judged face while a line is said (fault: seen < .35)."""
    x = _j(r)
    if x is None or not x["says"]:
        return None
    v = [1 - f["seen"] for f in x["face_hidden"] if not (x["ots"] and not f["says"])]
    return max(v) if v else None


def j_edge(r, film, t):
    """judge_edge_cut: how deep inside the cut band a head is (head 15-85% in frame): min(s - .15, .85 - s) over heads,
    and props (20-80%, not past the top) likewise; > 0 is a cut."""
    x = _j(r)
    if x is None:
        return None
    v = [min(s - .15, .85 - s) for _, s in x["edge_heads"]] + [min(s - .2, .8 - s) for _, s, side in x["edge_props"] if side != "top"]
    return max(v) if v else -1


def j_draw(r, film, t):
    """judge_draw_through: the lesser in-front share of a body-prop overlap of at least 4% of the body (fault >= .15)."""
    x = _j(r)
    if x is None:
        return None
    v = [m for a, k, ty, ov, m in x["draw_props"] if ov >= .04 and ty not in ("house", "room")]
    return max(v) if v else 0


def j_small(r, film, t):
    """judge_subject_small: 1 - the smallest subject height share (fault: height < .15, i.e. value > .85); the opening
    shot not judged."""
    x = _j(r)
    if x is None or x["first"]:
        return None
    v = [1 - h for _, h in x["small"]["heights"]]
    return max(v) if v else None


MEASURES = {
    "RULE back_of_head": dict(rule="back_of_head", measure=lambda r, f, t: rule_fired("back_of_head")(r, f, t), bar=.5),
    "RULE interpenetration": dict(rule="interpenetration", measure=lambda r, f, t: rule_fired("interpenetration")(r, f, t), bar=.5),
    "RULE action_seen": dict(rule="action_seen", measure=lambda r, f, t: rule_fired("action_seen")(r, f, t), bar=.5),
    "back_of_head (as is)": dict(rule="back_of_head", measure=back_old, bar=1.0),
    "back_of_head (main figure turned away)": dict(rule="back_of_head", measure=lambda r, f, t: back_main(r, f, t), bar=.5),
    "back_of_head (face share of a main person)": dict(rule="back_of_head", measure=lambda r, f, t: back_share(r, f, t), bar=-.08),
    "G1b listener": dict(rule="back_of_head", measure=listener, bar=-.08),
    "judge_face_hidden": dict(rule="face_hidden", cls=["face hidden"], measure=j_face, bar=.65, prefix="judge-"),
    "judge_edge_cut": dict(rule="edge_crop", measure=j_edge, bar=0., prefix="judge-"),
    "judge_draw_through": dict(rule="interpenetration", measure=j_draw, bar=.15 - 1e-9, prefix="judge-"),
    "judge_subject_small": dict(rule="empty_frame", cls=["speaker small on a wide", "mostly empty ground"], measure=j_small, bar=.85, prefix="judge-"),
}


def _area(b):
    return max(0, b[2] - b[0]) * max(0, b[3] - b[1])


def back_main(r, film, t, angle=110):
    """back of head, as the reviewer saw it: a person who is not saying the line, at least half in frame, turned past
    `angle`, whose head is drawn at least as large as the shot's main heads: head area over the largest head of a
    person in frame (1.0 = the biggest head in the picture). The old measure asked for a frame-sized head (15% of the
    frame) and missed every back of a listener in a two-shot (0.6% of the frame, as big as the speaker's)."""
    x = _row(r)
    if x is None or r.get("_idiom") == "establish":
        return None
    sp = x.get("sayer", x.get("who"))
    hs = [h for h in x["heads"] if h["face"] and (h["body_in"] or 0) > .5 and h.get("hb")]
    if not hs:
        return 0.
    top = max(_area(h["hb"]) for h in hs) or 1
    v = [_area(h["hb"]) / top for h in hs if h["id"] != sp and h["angle"] > angle]
    return max(v) if v else 0.


def back_share(r, film, t, rel=.5, only_subject=False):
    """back of head as the reviewer saw it (calib): the least face share (film.faceShare: cos pitch x cos turn, the
    cap's brim; 0 = a true profile, < 0 the back) of a PERSON who is not saying the line, at least half in frame, with a
    head drawn at least `rel` of the largest head in the picture, negated (bigger = worse). Not judged: the opening
    establishing shot, and an over-the-shoulder shot (its shoulder is meant to be a back: the reviewer never flagged
    one). demo-cams 2.8 s at f13feda: Sam 86 degrees round from a lens 31 degrees up, share 0.06, read as a back; the
    yaw-only 110 degree test and the 15%-of-frame size passed him. Needs the probe's preset/cwho (probe 3 on)."""
    x = _row(r)
    if x is None or r.get("_idiom") == "establish":
        return None
    sp = x.get("sayer", x.get("who"))
    hs = [h for h in x["heads"] if h["face"] and h["kind"] == "human" and (h["body_in"] or 0) > .5 and h.get("hb")]
    if not hs:
        return None
    # an over-the-shoulder shot's shoulder (its camera's who) is let off while someone else's face is seen in it: the
    # reviewer passed demo-cams sam_ots (Sam's face past Mira's shoulder) and flagged miras-letter's ots (only her back)
    shoulder = set(x.get("cwho") or []) if x.get("preset") == "over_shoulder" else set()
    if shoulder and not any(h["share"] > .3 for h in hs if h["id"] not in shoulder):
        shoulder = set()
    top = max(_area(h["hb"]) for h in hs) or 1
    # who is judged: the shot's subject (the cut's subject, or the camera's who) at any time; anyone else only while a
    # line is said. The reviewer passed a walker's back in a wide that follows someone else (demo-street 4.8-7.9 s, Sam
    # behind Ada's walk; demo-life 2.8 s), and flagged the backs of listeners during lines (demo-chars, demo-cams).
    subj = set(r.get("_subject") or []) | (set(x.get("cwho") or []) - shoulder if x.get("preset") != "over_shoulder" else set())
    v = [-h["share"] for h in hs if h["id"] != sp and h["id"] not in shoulder and _area(h["hb"]) / top >= rel
         and (h["id"] in subj or (sp and not only_subject))]
    return max(v) if v else None


def rule_fired(name):
    """the rule's own verdict at that frame on the reviewed picture (the probe's rules[name]: today's file injected, or
    the 2ed5513 file for the before column): 1 when it names a fault, 0 when not, None when it cannot be asked."""
    def m(r, film, t):
        x = _row(r)
        if x is None:
            return None
        v = (x.get("rules") or {}).get(name)
        return None if v is None or v == "no at" else float(bool(v))
    return m
