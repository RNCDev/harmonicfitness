"""When each part of a workout comes in its MP3, for the web's Logs page: the exercise playing now, and where to jump.

A block build's record says what each block is and whose (`blocks`), so its steps are read from those. Any other
build records when each segment starts (`timeline` in <name>.build.json, since 0.115.0, as the render laid it out).
An older one is estimated from its draft's planned seconds, stretched to the length the MP3 came out, and only when
the draft is still the one that was built."""
import hashlib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog  # noqa: E402
import draft  # noqa: E402
import errors  # noqa: E402

WARM = re.compile(r"\b(?:warm|rehears)", re.IGNORECASE)
COOL = re.compile(r"\bcool", re.IGNORECASE)


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 86400


def _recorded(rec):
    """([(start, label)], the MP3's seconds) as the render recorded them, or None."""
    rows, total = rec.get("timeline"), rec.get("actual_s")
    if not isinstance(rows, list) or not rows or not _number(total):
        return None
    if not all(isinstance(r, dict) and _number(r.get("at")) and isinstance(r.get("label"), str) for r in rows):
        return None
    out = [(r["at"], r["label"]) for r in rows]
    return (out, total) if out == sorted(out, key=lambda r: r[0]) and out[-1][0] < total else None


def _blocks(rec):
    """(the block rows, the MP3's seconds) as a block draft's render recorded them, or None."""
    rows = rec.get("blocks")
    found = _recorded({"timeline": rows, "actual_s": rec.get("actual_s")})
    if not found or not all(r.get("kind") in ("talk", "rest", "work", "change") and isinstance(r.get("movement"), str)
                            for r in rows):
        return None
    return rows, found[1]


def _estimated(rec, text):
    """The same from the draft's planned seconds, or None when `text` isn't the draft that was built."""
    if not text or hashlib.sha256(text.encode("utf-8")).hexdigest() != rec.get("draft_sha256"):
        return None
    try:
        segments = draft.parse(text)
    except errors.DraftError:
        return None
    planned = sum(s["seconds"] for s in segments)
    total = rec.get("actual_s")
    total = total if _number(total) and total > 0 else planned
    out, at = [], 0
    for s in segments:
        out.append((at * total / planned, s["label"]))
        at += s["seconds"]
    return out, total


def of(rec, text, movements):
    """{"exact", "seconds", "steps": [{"at", "kind", "part", "what"}]} for a build's record, its draft's text (or None)
    and the movements the log names; None when neither says when anything comes. `kind` is movement, rest or talk,
    `part` warm-up, work or cool-down, and `what` a movement's name, on a movement alone."""
    blocks, exact = _blocks(rec), True
    if blocks:
        rows, total = blocks
    else:
        found = _recorded(rec)
        if found is None:
            found, exact = _estimated(rec, text), False
        if found is None:
            return None
        rows, total = [{"at": at, "label": label} for at, label in found[0]], found[1]
    words = (draft.declared(text) if text else []) + list(movements) + [r["movement"] for r in rows if r.get("movement")]
    names = catalog.shown_names(catalog.default(), list(dict.fromkeys(words)))
    known = draft.forms(names)
    second = draft.second_sides(rows) if blocks else set()
    steps = []
    for i, row in enumerate(rows):
        label = row["label"]
        if not blocks:
            what, kind = draft.belongs(label, known)
        elif row["kind"] == "change" or i in second:   # a set's two sides are one step, from the first
            continue
        elif row["kind"] == "work":
            what, kind = draft.shown(row["movement"], names), "movement"
        else:
            what, kind = None, row["kind"]
        part = "warm-up" if WARM.search(label) else "cool-down" if COOL.search(label) else "work"
        step = {"at": round(row["at"], 1), "kind": kind, "part": part}
        if kind == "movement":
            step["what"] = what
        steps.append(step)
    return {"exact": exact, "seconds": round(total, 1), "steps": steps} \
        if any(s["kind"] == "movement" for s in steps) else None
