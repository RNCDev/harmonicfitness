"""A movement's short name said in full by code (`build --names`).

A writer says "push-ups" in a session of incline push-ups, "deadlifts" for its kettlebell deadlifts, "floor press"
in a set of single-arm floor press. Each short name is a movement of its own in the catalog, so the menu gate
refuses it (rightly: "push-ups" is the floor push-up, which may be off today's menu), and on the site a review was
asked to fix it, and often didn't: of 32 bench scripts on 2026-12-17, six still named one when the room was done.

Here code says the full name instead, where the short one names a movement off the draft's `movements:` line and
its words end the name of exactly one movement on that line ("push-ups" -> "incline push-ups"). The full name is
the movement the session already does, so the listener hears the same thing, only more exactly. Nothing else
changes: a name inside a [story], one after a negation ("no push-ups today"), one the movements: line declares,
and a short name two declared movements could both be ("presses" with a floor press and an overhead press) are
left as written, for the gate to judge.
"""
import re
from typing import List, Tuple

import catalog
import draft
import menu

STORY = re.compile(r"(\[story\].*?\[/story\])", re.IGNORECASE | re.DOTALL)


def _key(words: str) -> str:
    return menu._norm(words).replace("-", " ")


def _forms(words: str) -> set:
    key = _key(words)
    return {key, key[:-1] if key.endswith("s") else key, key[:-2] if key.endswith("es") else key}


def _within(form: str, whole: str) -> bool:
    """Whether `form`'s words are `whole`'s tail ("push-up" of "incline push-up"), or are its words in order ending
    on its last ("single-arm row" of "single-arm band row", 2026-12-17: a script's "single-arm rows" for its band
    rows named the dumbbell one, off the menu, and stopped the build)."""
    if whole == form:
        return False
    if f" {whole}".endswith(f" {form}"):
        return True
    a, b = form.split(), whole.split()
    if len(a) < 2 or a[-1] != b[-1]:
        return False
    it = iter(b)
    return all(w in it for w in a)


def candidates(said: str, names: List[Tuple[str, str]]) -> dict:
    """{movement id: its name} for each declared movement whose name `said` is within (_within); `names` is
    (movement id, a name or alias) for every declared movement."""
    hits = {}
    for mid, n in names:
        whole = _key(n)
        if any(_within(form, whole) for form in _forms(said)):
            hits.setdefault(mid, n)
    return hits


def full_name(said: str, names: List[Tuple[str, str]]) -> str:
    """The one declared movement's name `said` is the tail of, or "" when none or several are."""
    hits = candidates(said, names)
    return next(iter(hits.values())) if len(hits) == 1 else ""


def in_label(label: str, hits: dict, names: List[Tuple[str, str]]) -> str:
    """Of several movements a short name could be, the one the segment's label names ("deadlifts" in a segment
    labelled "Kettlebell deadlift set 2", with a sumo deadlift declared too), or ""."""
    key = " " + _key(label) + " "
    found = {mid for mid, n in names if mid in hits and f" {_key(n)} " in key}
    return hits[found.pop()] if len(found) == 1 else ""


def _inflect(name: str, said: str) -> str:
    """`name` in the number and case `said` was in: "incline push-up" for "Push-ups" is "Incline push-ups"."""
    out = name
    if _key(said).endswith("s") and not _key(name).endswith("s"):
        out += "es" if re.search(r"(s|sh|ch|x)$", name) else "s"
    return out[:1].upper() + out[1:] if said[:1].isupper() else out


def _replace(text: str, said: str, full: str, names: List[Tuple[str, str]]) -> Tuple[str, int]:
    """Each `said` in `text` outside a story, not already part of `full` or the start of another of `names`, said as `full`."""
    words = [re.escape(w) for w in re.split(r"[\s-]+", said.strip()) if w]
    rx = re.compile(r"(?<![\w-])(?:(an?)(\s+))?(" + r"[\s-]+".join(words) + r")(?![\w-])", re.IGNORECASE)
    tail = any(f" {_key(full)}".endswith(f" {form}") for form in _forms(said))
    head = " ".join(_key(full).split()[:-len(_key(said).split())]) if tail else ""   # "incline" of "incline push-up"
    longer = [_key(n)[len(_key(said)):] for _, n in names if _key(n).startswith(_key(said) + " ")]   # "march"
    done = 0

    def one(m):
        nonlocal done
        before = " ".join(re.findall(r"[a-z']+", catalog.fold(m.string[max(0, m.start(3) - 60):m.start(3)])))
        if head and (" " + before).endswith(" " + head):
            return m.group(0)   # already the full name
        after = _key(re.split(r"[.!?,;:\n]", m.string[m.end():m.end() + 60])[0])   # "split squat. Hold it" is no hold
        if any(re.match(re.escape(rest.strip()) + r"\b", after) for rest in longer):
            return m.group(0)   # the "glute bridge" of a declared "glute bridge march"
        if menu.negated(" ".join(before.split()[-menu.BEFORE:])):
            return m.group(0)   # "no push-ups today"
        done += 1
        article = m.group(1) or ""   # "a push-up" is "an incline push-up"
        if article:
            an = re.match(r"(?!uni|use|one)[aeiou]", full, re.IGNORECASE)
            article = article[0] + ("n" if an else "") + m.group(2)
        return article + _inflect(full, m.group(3))
    parts = STORY.split(text)
    out = [p if STORY.fullmatch(p) else rx.sub(one, p) for p in parts]
    return "".join(out), done


def expand(cat: catalog.Catalog, text: str) -> Tuple[str, int]:
    """(`text` with each short name said in full, how many were changed). A draft with no movements: line comes
    back as it is."""
    declared = {}
    for word in draft.declared(text):
        m = catalog.resolve(cat, word.strip())
        if m is not None:
            declared[m.id] = m
    if not declared:
        return text, 0
    names = [(mid, n) for mid, m in declared.items() for n in [m.name] + list(m.aliases)]
    lines = text.split("\n")
    first = next((k for k, ln in enumerate(lines) if ln.startswith("@@")), len(lines))
    head, body = "\n".join(lines[:first]), "\n".join(lines[first:])
    coaching = STORY.sub(" ", re.sub(r"^@@.*$", " ", body, flags=re.MULTILINE))
    changed = 0
    seen = set()
    for mid, said, before in menu.mentions(cat, coaching):
        if mid in declared or mid == menu.UNLISTED or _key(said) in seen:
            continue
        hits = candidates(said, names)
        if not hits:
            continue
        seen.add(_key(said))
        segs = re.split(r"(^@@.*$)", body, flags=re.MULTILINE)   # labels are never spoken: left as they are
        n_all = 0
        for k, part in enumerate(segs):
            if part.startswith("@@"):
                continue
            # one movement it could be, or of several the one this segment's label names (2026-12-17: "deadlifts"
            # in a kettlebell deadlift's set, with a sumo deadlift declared, stopped the build)
            full = (next(iter(hits.values())) if len(hits) == 1 else
                    in_label(segs[k - 1] if k and segs[k - 1].startswith("@@") else "", hits, names))
            if not full:
                continue
            segs[k], n = _replace(part, said, full, names)
            n_all += n
        body = "".join(segs)
        changed += n_all
    return (head + ("\n" if head and body else "") + body if changed else text), changed


def said(n: int) -> str:
    return f"Names: {n} short name{'s' if n != 1 else ''} said in full." if n else ""
