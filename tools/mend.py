"""A block draft made ready to record by code (tools/build.py), so its wording never stops a build and is never sent
back to its writer. The plan is where the session is made safe (the screen, the menu, the blocks' own fields); of the
words, two things are held, by taking a sentence out rather than refusing the script:

    the body    a sentence that names a movement off today's menu, or sends a one-sided movement to the other side, by
                the menu check's own rules (menu.strays, menu.block_sides)
    the clock   talk longer than its block, a sentence at a time, the least needed first (trimmed)

And a welcome that leaves out who made the session, when to stop or today's limits is given that line. The rest is what
a voice can read: figures in words, symbols and marks written plainly, passages short enough for one clip.
"""
import json
import re
import unicodedata

import blocks
import draft

SENTENCES = re.compile(r"(?<=[.!?])\s+")
MARK = re.compile(r"(\[[^\]]*\])")
LETTERS = str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "ß": "ss", "æ": "ae", "Æ": "Ae", "œ": "oe", "Œ": "Oe",
                         "đ": "d", "Đ": "D", "ı": "i", "ð": "d", "Ð": "D", "þ": "th", "Þ": "Th"})
SYMBOLS = {"&": " and ", "%": " percent", "+": " plus ", "=": " equals ", "@": " at ", "°": " degrees", "×": " times ",
           "/": " or "}
SMALL = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
         "eighteen nineteen").split()
TENS = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split()
ORDINALS = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth",
            "twelve": "twelfth"}
ABBREVIATED = {"lb": "pounds", "lbs": "pounds", "kg": "kilos", "kgs": "kilos", "sec": "seconds", "secs": "seconds",
               "min": "minutes", "mins": "minutes", "hr": "hours", "hrs": "hours", "e.g.": "for example", "i.e.": "that is",
               "vs": "versus", "vs.": "versus", "etc.": "and so on", "approx": "about", "approx.": "about", "RPM": "turns a minute",
               "RPE": "effort", "BPM": "beats a minute", "mph": "miles an hour", "km": "kilometers", "Dr.": "Doctor",
               "St.": "Saint", "w/": "with "}
FIGURE = re.compile(r"(\$?)(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(st|nd|rd|th|s)?(?![\d])")

MADE_BY = "An AI made this session, not a human trainer, so use your own good judgment."
WHEN_TO_STOP = "Sharp pain means leave that move. Chest pain, or feeling faint, means stop and get help."
# a sentence that says when to stop or ease off: cut only when a block has nothing else left to lose
WARNS = re.compile(r"\b(?:pain\w*|hurts?|pinch\w*|sharp|numb\w*|tingl\w*|dizz\w*|faint\w*|light-?headed|ach(?:e|es|ing)|sore|doctor|surgeon|"
                   r"clinician|physio\w*|stop|skip|ease off|back off)\b", re.IGNORECASE)
A_SIDE = re.compile(r"\b(?:left|right|low|lower) [a-z]+", re.IGNORECASE)
SHARP = re.compile(r"\bsharp|\bstabb|\bhurts?\b", re.IGNORECASE)
HEART = re.compile(r"\bchest\b[^.!?]*\b(?:pain|tight|pressure|hurt)|\b(?:pain|tight\w*|pressure)\b[^.!?]*\bchest\b|\bfaint|"
                   r"\blight-?headed|\bpass(?:ing)? out", re.IGNORECASE)


# --- what a voice can read

def number(n):
    """A whole number in words."""
    if n < 20:
        return SMALL[n]
    if n < 100:
        return TENS[n // 10] + (f"-{SMALL[n % 10]}" if n % 10 else "")
    for size, name in ((10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand"), (100, "hundred")):
        if n >= size:
            rest = n % size
            return f"{number(n // size)} {name}" + (f" {'and ' if rest < 100 else ''}{number(rest)}" if rest else "")


def _figure(m):
    money, whole, part, end = m.groups()
    n = int(whole.replace(",", ""))
    if len(whole) == 4 and not money and not part and (1100 <= n < 2000 or 2010 <= n < 2100):   # a year
        tail = n % 100
        said = number(n // 100) + " " + ("hundred" if not tail else f"oh {number(tail)}" if tail < 10 else number(tail))
    else:
        said = number(n)
    if part:
        said += " point " + " ".join(SMALL[int(d)] for d in part)
    if end == "s":
        said = said[:-1] + "ies" if said.endswith("y") else said + "s"
    elif end:
        head, last = re.fullmatch(r"(.*?)([a-z]+)", said).groups()
        said = head + ORDINALS.get(last, last[:-1] + "ieth" if last.endswith("y") else last + "th")
    said += " dollars" if money else ""
    before, after = m.string[:m.start()][-1:], m.string[m.end():][:1]   # "F1" is "F one", "3D" is "three D"
    return " " * before.isalpha() + said + " " * after.isalpha()


def readable(text):
    """`text` with nothing in it a voice can't read (tts_build.lint_line), its [pause] marks as they were."""
    import tts_build

    def plain(words):
        words = re.sub(r"^\s*(?:#{1,6}|[-*+>|]|\d+[.)])\s+", "", words)
        words = tts_build.SSML_RE.sub(" ", words)
        words = re.sub(r"(?:\.{3,}|…)(?=\s*$)", ".", words)
        words = re.sub(r"\s*(?:\.{3,}|…)", ",", words)
        words = tts_build.ABBREV_RE.sub(lambda m: " " * m.string[:m.start()][-1:].isdigit()
                                        + ABBREVIATED.get(m.group(0), " ".join(m.group(0).replace(".", ""))), words)
        words = FIGURE.sub(_figure, words)
        words = "".join(SYMBOLS.get(c, c) for c in words.translate(LETTERS))
        words = "".join(c if ord(c) < 128 or c in tts_build.ALLOWED_NON_ASCII else
                        "".join(x for x in unicodedata.normalize("NFKD", c) if ord(x) < 128) or " " for c in words)
        return "".join(" " if c in tts_build.FORBIDDEN_CHARS else c for c in words)
    said = " ".join("".join(x if MARK.fullmatch(x) else plain(x) for x in MARK.split(text)).split())
    return re.sub(r" (?=[,.!?;:](?:\s|$))", "", said)


# --- a block's paragraphs, as [role, text]

def _paras(seg):
    return [[role, text] for role, text in draft.role_lines(seg)]


def _lines(paras, start=0):
    """Paragraphs as a segment's own lines, each in its role's wrapper."""
    out = []
    for role, text in paras:
        out += [text, ""] if role == "cue" else [f"[{role}]", text, f"[/{role}]", ""]
    return [(start, line) for line in out]


def _with(seg, paras):
    return dict(seg, lines=_lines(paras, seg["start"]))


def _words(text):
    import tts_build
    return len(tts_build.WORD_RE.findall(draft.PAUSE_RE.sub(" ", text)))


def _without(paras, p, s):
    """The paragraphs without sentence `s` of paragraph `p`."""
    said = SENTENCES.split(paras[p][1])
    left = " ".join(said[:s] + said[s + 1:])
    return [*paras[:p], *([[paras[p][0], left]] if _words(left) else []), *paras[p + 1:]]


def _one_go(role, text, voice):
    """A passage too long to say in one go as two or more, parted at the sentence nearest its middle, or the word."""
    import tts_build
    if not any(words and tts_build.long_clip(words, voice, None) for words, _ in draft.spans(text)):
        return [[role, text]]
    said, joint = SENTENCES.split(text), " "
    said = said if len(said) > 1 else re.split(r"(?<=[,;:])\s+", text)
    said = said if len(said) > 1 else MARK.sub(" ", text).split()
    if len(said) < 2:
        return [[role, text]]
    lengths = [len(joint.join(said[:i])) for i in range(1, len(said))]
    cut = 1 + min(range(len(lengths)), key=lambda i: abs(lengths[i] - len(text) / 2))
    return _one_go(role, joint.join(said[:cut]), voice) + _one_go(role, joint.join(said[cut:]), voice)


def _spoken(paras, voice):
    """The paragraphs with none that a voice garbles: no word on its own, and nothing too long for one clip."""
    out = []
    for role, text in paras:
        if any(words and _words(words) < 2 for words, _ in draft.spans(text)):
            text = " ".join(draft.PAUSE_RE.sub(" ", text).split())
        if not _words(text):
            continue
        if _words(text) < 2 and not blocks.CUE.fullmatch(text):
            if out and out[-1][0] == role:
                out[-1][1] += " " + text
                continue
            text = f"And {text[0].lower()}{text[1:]}"
        out.append([role, text])
    return [one for role, text in out for one in _one_go(role, text, voice)]


# --- the body

def _limits(menu):
    """Each of today's limits as (how a coach may name it, the playbook's own line for it, whether it has a side)."""
    import playbook
    areas = playbook.shipped().areas
    for row in (menu.get("request") or {}).get("limits") or []:
        area, _, rest = row.partition("=")
        level, _, side = rest.partition(":")
        side = side if side in ("left", "right") else ""
        lv = areas[area].levels.get(level) if area in areas else None
        line = playbook._sided(lv.opening, level, side) if lv and lv.opening else ""
        part = area.split("-")[-1]
        called = re.search(rf"\b{side} ([a-z]+)", line) if side else None
        parts = "|".join({part, called.group(1) if called else part})
        whose = side or "(?:your|the|that|low|lower)"
        yield (re.compile(rf"\b{whose}\s+(?:\w+\s+)?(?:{parts})s?\b", re.IGNORECASE),
               line or f"Go easy on your {side + ' ' if side else ''}{area.replace('-', ' ')} today, and stop if it complains.",
               bool(side))


def _says(named, sided, text):
    """Whether `text` says a limit: names it with its side, or, with no side to name, with care in the same sentence
    ("the gang's back" and "shoulders get some love" say nothing of one)."""
    import menu as gate
    return any(named.search(x) and (sided or gate.CARE.search(x) or WARNS.search(x)) for x in SENTENCES.split(text))


def _owed(paras, menu):
    """The lines a welcome still needs: a story, or a spare that may never be heard, says none of it."""
    import menu as gate
    said = " ".join(text for role, text in paras if role not in ("story", "extra"))
    out = [] if gate.AI_LINE.search(said) or re.search(r"\bartificial intelligence\b", said, re.I) else [MADE_BY]
    out += [] if SHARP.search(said) and HEART.search(said) else [WHEN_TO_STOP]
    return out + [line for named, line, sided in _limits(menu) if not _says(named, sided, said) and line not in said]


def _unsafe(cat, on_menu, declared, segments, i, role, sentence, said=()):
    """Whether the menu check would stop on this sentence, said in block `i` alone, or, in talk, after what's `said`
    there: a sentence is about the movement named before it."""
    import menu as gate
    alone = _with(segments[i], [*(said if segments[i]["kind"] == "talk" else ()), [role, sentence]])
    ahead = [dict(seg, lines=[]) for seg in segments[i + 1:]]
    return bool(gate.strays(cat, on_menu, declared, alone) or gate.block_sides(cat, on_menu, [alone, *ahead]))


# --- the clock

VITAL = 2.5   # a judged story sentence's place among the cuts (_cuts: 1 and its score) from which the story is lost without it


def missed_path(draft_path):
    """Where a script's story sentences are kept with how much each would be missed (missed), beside its draft."""
    return draft_path.removesuffix(".draft.txt") + ".missed.json"


def missed(path):
    """{a story's sentence: how much it would be missed, 0 (not at all) to 2 (the story is lost without it)}, as the web app
    judged it (webapp/agent/judge.py) beside this draft; {} where nobody did."""
    try:
        with open(missed_path(path), encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, ValueError):
        return {}
    return {k: min(max(v, 0), 2) for k, v in got.items() if isinstance(v, (int, float))} if isinstance(got, dict) else {}


def _cuts(paras, welcome, judged=None):
    """[(how much it would be missed, paragraph, sentence)] for every sentence that could go: talk from its end, then
    the middle of a story (or, `judged`, the sentence it needs least), then how to set up, and a warning (WARNS) after all
    of them; never the welcome's safety, nor a block's only sentence. The welcome's safety is what it says of an AI, of
    pain, and of care or a side of the body, in whatever paragraph the writer put it."""
    import menu as gate

    def owed(x):
        return bool(WARNS.search(x) or gate.AI_LINE.search(x) or gate.CARE.search(x) or A_SIDE.search(x))
    out = []
    told = [(p, s) for p, (role, text) in enumerate(paras) if role == "story" for s in range(len(SENTENCES.split(text)))]
    for p, (role, text) in enumerate(paras):
        said = SENTENCES.split(text)
        for s in range(len(said)):
            last = s == len(said) - 1
            if welcome and role not in ("story", "extra") and owed(said[s]):
                continue
            if role != "story" and WARNS.search(said[s]):
                out.append((9, p, s))
            elif role in ("cue", "after") and (last or WARNS.search(said[-1])):
                out.append((0, p, s))
            elif role == "story":
                known = (judged or {}).get(said[s])
                out.append(((1 if (p, s) not in (told[0], told[-1]) else 3) if known is None else 1 + round(known, 1), p, s))
            elif role == "setup":
                out.append((4 if last else 2, p, s))
            elif role == "safety" and (s or last) and not welcome:
                out.append((5, p, s))
    return out if sum(len(SENTENCES.split(text)) for role, text in paras if role != "extra") > 1 else []


def trimmed(seg, before, after, length, limit, may_lose=None, judged=None):
    """(the block with no more talk than its time holds, the sentences taken out): the shortest one that makes it fit,
    of those least missed, else the longest of them and look again. `may_lose` is how many cues may be left out whole
    (blocks.place), None for any number; `judged` how much each story sentence would be missed (missed): one a story is
    lost without goes only where the smaller things together don't make room, however well it would fit alone."""
    if judged:
        spared = _trimmed(seg, before, after, length, limit, may_lose, judged, VITAL)
        if spared:
            return spared
    return _trimmed(seg, before, after, length, limit, may_lose, judged)


def _trimmed(seg, before, after, length, limit, may_lose, judged, under=None):
    """trimmed, taking only what would be missed less than `under`; None where that isn't enough."""
    paras, gone = _paras(seg), []

    def misses(some):
        one = blocks.place(_with(seg, some), before, after, length, limit)
        return bool(one.over) or may_lose is not None and len(one.dropped) > may_lose
    while misses(paras):
        cuts = [c for c in _cuts(paras, before is None, judged) if under is None or c[0] < under]
        if not cuts:
            if under is not None:
                return None
            break
        def words(cut):
            return len(SENTENCES.split(paras[cut[1]][1])[cut[2]])
        fits = next((cut for cut in sorted(cuts, key=lambda c: (c[0], words(c))) if not misses(_without(paras, *cut[1:]))), None)
        cut = fits or min(cuts, key=lambda c: (c[0], -words(c)))
        gone.append(SENTENCES.split(paras[cut[1]][1])[cut[2]])
        paras = _without(paras, *cut[1:])
    return (_with(seg, paras) if gone else seg), gone


def fit(segments, placed, length, limit):
    """Trim, in place, each block the real clips run over (`placed`), and say which sentences went: the recording's last
    word on the time, since a voice may run slower than its pace said."""
    out = []
    for i, (seg, one) in enumerate(zip(segments, placed)):
        if one.over:
            new, gone = trimmed(seg, segments[i - 1] if i else None, segments[i + 1] if i + 1 < len(segments) else None,
                                length, limit)
            seg["lines"] = new["lines"]
            out += [(i + 1, x) for x in gone]
    return out


# --- the whole draft

def mend(text, cat, menu, voice, bed, judged=None):
    """(a block draft's text ready to record, what was done, a line each). A block with no words yet is left alone, and
    so is `text` where nothing needs doing. `menu` is today's, or {} where there's none to hold the words to; `judged` is
    missed()'s."""
    import catalog
    import retime
    segments = draft.parse(text)
    head, written = retime._split(text)
    on_menu = {e["id"]: e for e in menu.get("movements", [])}
    declared = {m.id for m in (catalog.resolve(cat, w.strip()) for w in draft.declared(text)) if m}
    length, limit = blocks._pace(voice).length, draft.max_silence(bed)
    done, changed = [], False
    for i, seg in enumerate(segments):
        had = _paras(seg)
        if not any(_words(x) for _, x in had):
            continue
        paras = [["cue" if role == "setup" and seg["kind"] == "rest" and not seg["movement"] else role, readable(x)]
                 for role, x in had]
        kept = []
        for role, x in paras:
            left = []
            for sentence in SENTENCES.split(x):
                if on_menu and _unsafe(cat, on_menu, declared, segments, i, role, sentence,
                                       [one for one in (*kept, [role, " ".join(left)]) if one[1]]):
                    done.append(f'taken out, not for them today (#{i + 1}): "{sentence}"')
                else:
                    left.append(sentence)
            kept.append([role, " ".join(left)])
        welcome = i == 0 and len(segments) > 1 and menu.get("excerpt_from", 1) == 1
        paras = _spoken(kept, voice)
        if welcome:
            owed = _owed(paras, menu)
            paras[1:1] = _spoken([["safety", line] for line in owed], voice)   # after the hello
            done += [f'said for the coach (#1): "{line}"' for line in owed]
        after = segments[i + 1] if i + 1 < len(segments) else None
        before = segments[i - 1] if i else None
        new, gone = trimmed(_with(seg, paras), before, after, length, limit, blocks.MAY_LOSE, judged)
        done += [f'taken out to fit its time (#{i + 1}): "{x}"' for x in gone]
        if welcome and blocks.place(new, before, after, length, limit).over:   # its own safety is too long to fit
            new = _with(seg, _spoken([["safety", line] for line in _owed([], menu)], voice))
            done.append("the welcome didn't fit, so it's only what they must hear (#1)")
        if _paras(new) != had:
            seg["lines"] = new["lines"]
            written[i]["lines"], changed = [line for _, line in new["lines"]], True
    return (retime._join(head, written) if changed else text), done
