"""The lint: what a voice can read cleanly and how long a draft will speak, and the clean transcript.

The draft format (the `movements:` line, `@@ <seconds> | <label>` markers, [pause], [chime] and
[hold]) is defined in draft.py. Markers are stripped on export. ./harmonicfitness build runs lint(), prints
render_report() and writes export_text(); with --lint-only it stops there.

What must hold: every line a voice can read cleanly (no digits, symbols, abbreviations or markup), every
paragraph short enough to speak in one clip, no clip of a single word, and the whole workout's predicted
length within five percent of plan. A segment far off its slot (under 80 or over 110 percent) is flagged in the table to help place
the fix, but only the total is held to plan; with strict=True the flags count as issues. No silence may run
longer than MAX_SILENCE (eight seconds: a fixed [hold], a bare hold's share of the spare time, pauses and the
breaks between paragraphs, added up until something sounds), since a listener with no screen hears a long
silence as a dropped earbud; the coach talks through the work instead.
How the script should sound (varied openings, the listener's name, friendly handoffs) is guidance in
knowledge/script.md, not a check. The predicted total must land inside the render's tolerance less
LINT_HEADROOM (more with an estimated pace), and the silence limit is BED_MAX_SILENCE with the pulse bed on.

With a voice, each segment's spoken length is predicted from that coach's pace (voices.py) and checked
against its planned seconds; without one, word count against `wpm` is the rough fallback.
"""
import os
import re
import sys
from dataclasses import dataclass, field
from typing import List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from draft import (BEAT, CHIME, CHIME_SECONDS, CUE_NAMES, HOLD, HOLD_RE, MARK_RE, MAX_CLIP, MAX_FILL, max_silence,  # noqa: E402
                   PAUSE_DEFAULT, PAUSE_MAX, PAUSE_RE, MIN_FILL, NUMBER_WORDS, PARAGRAPH_GAP, TOTAL_TOLERANCE, fill_flag, held_quiet, hold_mode, holds, is_held, is_mark,
                   count_of, cue_of, layout, mark_issue, mark_pieces, mark_words, paragraphs, plan, rep_stretches, REPS_TALK, silences, spans,
                   spoken, story_split, unstory)
import counts  # noqa: E402

# Characters a voice may announce or mispronounce.
FORBIDDEN_CHARS = set("#*_`|<>[]{}/\\@&%+=~^$°•→×")
ALLOWED_NON_ASCII = set("’‘“”…—–é")  # curly quotes, ellipsis (refused on its own), dashes, common accent

ABBREVIATIONS = [
    r"lbs?", r"kgs?", r"secs?", r"mins?", r"hrs?", r"e\.g\.", r"i\.e\.",
    r"vs\.?", r"etc\.", r"approx\.?", r"RPM", r"RPE", r"BPM", r"mph", r"km", r"Dr\.",
    r"St\.", r"Q[1-4]", r"YoY", r"QoQ", r"bps", r"w/",
]
ABBREV_RE = re.compile(r"(?<![A-Za-z])(" + "|".join(ABBREVIATIONS) + r")(?![A-Za-z])")

DIGIT_RE = re.compile(r"\d")
MD_LINE_RE = re.compile(r"^\s*(#{1,6}\s|[-*+]\s|\d+[.)]\s|>\s|\|)")
SSML_RE = re.compile(r"<[^>]+>")
DEFAULT_WPM = 185
# The lint aims this much inside the render's tolerance, so a voice that speaks a little off its predicted pace
# still lands the rendered total (an exit 2 comes after the whole render, and a web one is billed).
LINT_HEADROOM = 0.005            # a measured pace
LINT_HEADROOM_ESTIMATED = 0.01   # an estimated one (a web coach before its first render)
SOFT = "  warning: "   # a soft issue's prefix in the report: shown, never counted (Row.soft)
# With an estimated pace the lint checks the silences as if the voice spoke this much faster again: a new web voice
# spoke 20 percent faster than its sample (HarmonicFitness 0.40, Inworld), and the spare time its held rests gained
# rendered as 9 to 11 seconds of quiet. The estimate is already read voices.SAMPLE_FAST faster, so this is the rest
# of that 20 percent. Fixed pauses and holds don't change; bare holds, breaks and tails grow.
ESTIMATED_FAST = 1.11
# A measured pace still swings segment to segment: Fish's speech ran 0.90 to 1.08 of its prediction a segment over two
# thirty-minute workouts (2026-11-03), and a held segment whose breaks had taken all they could rendered the 6 s its
# talk ran short as a 15 s hold. So the silences are checked as if the voice ran this much fast there too.
MEASURED_FAST = 1.03
WORD_TOLERANCE = 0.08


def spoken_seconds(seg, voice, lead=0.0, rate=None, paras=None):
    """Predicted seconds for a segment; `lead` is the chime that opens it, if any.
    `rate` is the voice's pace (read once per lint); without it, it's looked up. `paras` is plan(seg),
    when the caller has it already."""
    from voices import clip_seconds
    paras = plan(seg) if paras is None else paras
    return lead + sum(clip_seconds(text, voice, rate) if spoken(text) else
                      CHIME_SECONDS if text == CHIME else mark_seconds(text, voice, rate)
                      for para in paras for text, _ in para) \
        + sum(pause for para in paras for _, pause in para) \
        + PARAGRAPH_GAP * max(len(paras) - 1, 0)


def mark_seconds(text, voice, rate=None):
    """A count's or cue's seconds with this coach (its recorded clips, or the count said in words by a coach
    without them), or 0 for anything else (or one the lint will refuse)."""
    from voices import clip_seconds
    if not is_mark(text) or mark_issue(text):
        return 0.0
    words = counts.in_words(text, voice)
    if words:   # a voice counts on the beat, not at its talking pace: "Four, three, two, one." took 4.1 s, not 1.4
        from voices import beat
        named = all(voice.get(k) for k in ("key", "engine", "model"))
        measured = beat(voice) if named else None   # this voice's own beat, once a build measured it
        if measured:
            return len(mark_pieces(text)) * measured
        if voice.get("cues"):   # a local coach says a short count at its talking voice, quicker than the beat
            return len(mark_pieces(text)) * counts.SPOKEN_PIECE
        return max(clip_seconds(words, voice, rate), len(mark_pieces(text)) * BEAT)
    return 0.0 if counts.missing(text, voice) else counts.seconds(text, voice)


def mark_problem(text, voice):
    """Why a count or cue can't play with this coach, or None."""
    issue = mark_issue(text)
    if issue:
        return issue
    if not voice:
        return None
    if counts.in_words(text, voice):
        return None   # said in words by the coach's voice
    gone = counts.missing(text, voice)
    if gone:
        return f"{text}: {voice.get('name', 'this coach')}'s cues/ folder has no clip for " + ", ".join(gone)
    return None


NUMBER_RANK = {w: i for i, w in enumerate(NUMBER_WORDS, 1)}
COUNTDOWN_RUN = 3   # number words counting down by one, in a row, that make a written-out countdown


def written_countdown(text):
    """The first run of COUNTDOWN_RUN or more number words counting down by one ("five, four, three"), or None."""
    words = [w.lower() for w in WORD_RE.findall(text)]
    for i in range(len(words) - COUNTDOWN_RUN + 1):
        run = words[i:i + COUNTDOWN_RUN]
        ranks = [NUMBER_RANK.get(w) for w in run]
        if all(ranks) and all(a - b == 1 for a, b in zip(ranks, ranks[1:])):
            return ", ".join(run)
    return None


def lint_line(lineno, line):
    issues = []
    if MD_LINE_RE.match(line):
        issues.append("markdown or list syntax at line start")
    line = MARK_RE.sub(" ", unstory(line))
    if SSML_RE.search(line):
        issues.append("tag markup (the voice may speak it)")
    bad = sorted({c for c in line if c in FORBIDDEN_CHARS})
    if bad:
        issues.append("forbidden characters: " + " ".join(bad))
    odd = sorted({c for c in line if ord(c) > 127 and c not in ALLOWED_NON_ASCII})
    if odd:
        issues.append("non-ASCII characters (emoji or symbols?): " + " ".join(odd))
    if DIGIT_RE.search(line):
        issues.append("digits: spell numbers and years out")
    for m in ABBREV_RE.finditer(line):
        issues.append(f"abbreviation '{m.group(0)}': spell it out")
    if re.search(r"\.\.\.|…", line):
        issues.append("an ellipsis: use a comma or a period (a local voice drops the words after one)")
    return [f"  line {lineno}: {i}" for i in issues]


WORD_RE = re.compile(r"[A-Za-z0-9’']+(?:-[A-Za-z0-9’']+)*")
# A clip (the words between two markers) of one word: Pocket TTS garbled "Begin." and "Hold." in every take
# of some coaches (2026-10-26, ten coaches, four seeds each), while two words ("Other way.") never failed.
MIN_CLIP_WORDS = 2


def long_clip(text, voice, rate):
    """What's wrong with a clip too long to speak in one go, or None: long clips drift and glitch."""
    from voices import clip_seconds
    secs = clip_seconds(text, voice, rate)
    return (f"  paragraph \"{' '.join(text.split()[:6])}...\" speaks for {secs:.0f}s; "
            f"split it into paragraphs under {MAX_CLIP:.0f}s") if secs > MAX_CLIP else None


def short_clip(text, hint=""):
    """What's wrong with a clip of fewer than MIN_CLIP_WORDS words, or None; `hint` ends the advice."""
    if len(WORD_RE.findall(text)) >= MIN_CLIP_WORDS:
        return None
    return (f"  \"{text}\" is one word between markers, and a voice (a local one most) can garble "
            f"a word on its own; give it two or more (\"Hold it there.\", \"And go.\"){hint}")


def word_count(lines):
    return sum(len(WORD_RE.findall(MARK_RE.sub(" ", unstory(l)))) for _, l in lines)


HELD_QUIET = 10.0   # a held segment's spare silence, in seconds, worth pointing out


@dataclass
class Row:
    """One segment's line in the lint table."""
    index: int
    label: str
    seconds: int
    words: int
    guide: int
    spoken: Optional[float] = None   # predicted seconds, with a voice
    diff: Optional[float] = None     # word count over or under the guide, without one
    flag: str = ""                   # "long" or "short" when far off its slot
    quiet: float = 0.0               # a held segment's spare seconds, spent silent at its holds
    clip_issues: List[str] = field(default_factory=list)
    line_issues: List[str] = field(default_factory=list)
    reps: List[str] = field(default_factory=list)   # each [reps N]'s timing, for the skeleton's table
    times: List[dict] = field(default_factory=list)   # each time said that isn't true where it's heard (time_said)
    quiets: List[tuple] = field(default_factory=list)   # each silence over the limit: (seconds, the words before it)
    rep_issues: List[str] = field(default_factory=list)   # also in clip_issues; a skeleton shows these alone
    # what code evens or places (--fill, --retime) and a listener barely hears: sides a few seconds apart, a time
    # check a few seconds off. Shown as warnings, never a stop: a build stopped for one sent the script back to be
    # written again, paid, for what no listener would notice (2026-12-17)
    soft: List[str] = field(default_factory=list)
    empty: bool = False   # still to be written: no words yet, or for a block the place for a line still waiting
    extra: int = 0        # a block's words in [extra] lines, said only where there's quiet to fill (not in `words`)

    @property
    def fill(self):
        return self.spoken / self.seconds if self.spoken is not None and self.seconds else None


@dataclass
class Report:
    rows: List[Row]
    strict: bool                        # segment flags count as issues
    wpm: float                          # the guide rate: the voice's rate on this draft, or --wpm
    voice: Optional[dict] = None
    pace: Optional[float] = None
    exact: bool = False                 # the voice's pace is measured, not estimated
    predicted: Optional[float] = None   # laid-out seconds of the whole workout, with a voice
    total_tolerance: float = TOTAL_TOLERANCE
    word_wpm: float = DEFAULT_WPM       # --wpm, for the estimate without a voice
    notes: List[str] = field(default_factory=list)   # issues of the whole draft (a web build over its allowance)
    sent: Optional[int] = None          # a web voice's characters sent to its service (the build's price)
    blocks: bool = False                # a block draft's: each row's guide is its word limit, and the total is exact

    @property
    def total_seconds(self):
        return sum(r.seconds for r in self.rows)

    @property
    def total_words(self):
        return sum(r.words for r in self.rows)

    @property
    def total_spoken(self):
        return sum(r.spoken or 0.0 for r in self.rows)

    @property
    def drift(self):
        if self.predicted is None or not self.total_seconds:
            return None
        return self.predicted / self.total_seconds - 1

    @property
    def total_off(self):
        return self.drift is not None and abs(self.drift) > self.total_tolerance

    @property
    def problems(self):
        n = sum(len(r.clip_issues) + len(r.line_issues) + (bool(r.flag) and self.strict) for r in self.rows)
        return n + int(self.total_off) + len(self.notes)

    def price(self, texts, max_chars=None):
        """For a voice a service speaks: the characters of every different text in `texts`, all a recording may send,
        which is the figure the listener approves and the build's allowance is held to; over `max_chars` is an issue."""
        if self.voice.get("backend") not in ("cloud", "remote"):
            return
        self.sent = sum(len(t) for t in set(texts) if t)
        if max_chars and self.sent > max_chars:
            self.notes.append(f"  the script speaks {self.sent:,} characters; this build may send at most "
                              f"{max_chars:,} (--max-chars)")


def lint(segments, voice=None, wpm=DEFAULT_WPM, min_fill=MIN_FILL, max_fill=MAX_FILL,
         total_tolerance=TOTAL_TOLERANCE, word_tolerance=WORD_TOLERANCE, strict=False, chime=True, max_chars=None,
         bed=False, headroom=True, rep_timer=None):
    """Check a parsed draft. With a voice, predicts spoken seconds from its pace,
    which is read once for the whole lint. `chime` says whether the render opens each segment after the
    first with the bell (--no-chime turns it off), so the prediction matches. `max_chars` is a web build's
    allowance (build --max-chars): a web voice's script over it is an issue; a local voice ignores it. `bed` is the
    pulse bed (settings.toml), which lets a quiet stretch run to BED_MAX_SILENCE. With `headroom`, the predicted
    total must land inside the render's tolerance less LINT_HEADROOM (more when the pace is estimated), so a
    voice a little off its prediction still lands the rendered total. `rep_timer(label, text before)` gives a
    [reps N] marker its (seconds a rep, movement name), or (None, why it can't be timed); without it, [reps N]
    is only stripped."""
    rate, exact, spokens, timeline = None, False, [], []
    limit = max_silence(bed)
    plans = [plan(seg) for seg in segments]   # as the render voices it, computed once
    if voice:
        from voices import clip_seconds, pace
        rate, exact = pace(voice)
        spokens = [spoken_seconds(seg, voice, CHIME_SECONDS if i and chime else 0.0, rate, plans[i])
                   for i, seg in enumerate(segments)]
        # The rate this voice speaks this draft's words at, speech alone, and each segment's fixed time
        # (holds, counts, chimes and paragraph breaks), so the guide column says how many words fill the
        # rest of the segment with this voice. Counting the fixed time in the rate made a talk-only rest's
        # guide a fifth to a third short.
        speech = [sum(clip_seconds(text, voice, rate) for para in plans[i] for text, _ in para if spoken(text))
                  for i in range(len(segments))]
        fixed = [max(spokens[i] - speech[i], 0.0) for i in range(len(segments))]
        # A skeleton's pauses with nothing between them yet run together as one, capped at PAUSE_MAX, but the
        # words written between them will part them: a breathing segment's eight pauses counted as ten seconds,
        # not forty, and asked for twice the words (2026-11-02). So until a segment has words, each counts alone.
        fixed = [f + _unparted_pauses(segments[i], plans[i]) if not word_count(segments[i]["lines"]) else f
                 for i, f in enumerate(fixed)]
        # The rate this draft's words are spoken at; until every segment has words, the voice's rate on a sample,
        # so the budgets stay the same from the skeleton through each pass that fills it.
        per_seg = [word_count(seg["lines"]) for seg in segments]
        guide_wpm = (sum(per_seg) / sum(speech) * 60 if sum(speech) and all(per_seg) else sample_wpm(voice, rate))
        timeline = layout([(spokens[i], max(len(plans[i]) - 1, 0), seg["seconds"], hold_mode(seg))
                           for i, seg in enumerate(segments)])
        quiet_spokens, quiet_timeline = spokens, timeline
        if headroom:   # a voice can run fast (an estimated pace more), and the spare time then grows into quiet
            fast = MEASURED_FAST if exact else ESTIMATED_FAST
            quiet_spokens = [spoken_seconds(seg, voice, CHIME_SECONDS if i and chime else 0.0, rate * fast,
                                            plans[i]) for i, seg in enumerate(segments)]
            quiet_timeline = layout([(quiet_spokens[i], max(len(plans[i]) - 1, 0), seg["seconds"], hold_mode(seg))
                                     for i, seg in enumerate(segments)])
    else:
        guide_wpm = wpm
    rows = []
    for i, seg in enumerate(segments, 1):
        reserved, rep_issues, rep_notes = _reps(i, seg, voice, rate, rep_timer, limit)
        guide = round(guide_wpm * max(seg["seconds"] - (fixed[i - 1] if voice else 0.0) - reserved, 0.0) / 60)
        if rep_notes:   # a later set is mostly talk before the go, which "briefly after" made writers leave out
            inside = round(guide_wpm * sum(n for n, _ in rep_notes) / 60)
            rep_notes = [note for _, note in rep_notes] + [
                f"      about {inside} of the {guide} words are cues inside the reps; the other {max(guide - inside, 0)}"
                " go before the go (the setup, the target, a self-check) and after the last rep"]
        row = Row(i, seg["label"], seg["seconds"], word_count(seg["lines"]), guide, reps=rep_notes,
                  rep_issues=rep_issues)
        row.empty = not row.words
        row.clip_issues += rep_issues
        if voice:
            row.spoken = spokens[i - 1]
            held = is_held(seg)
            row.flag = fill_flag(row.spoken, seg["seconds"], min_fill, max_fill, held=held)
            row.quiet = max(timeline[i - 1][1] - row.spoken, 0.0) if held else 0.0
            row.clip_issues += filter(None, (long_clip(text, voice, rate) for para in plans[i - 1]
                                             for text, _ in para if spoken(text)))
        else:
            row.diff = (row.words - guide) / guide if guide else 0
            if abs(row.diff) > word_tolerance:
                row.flag = "long" if row.diff > 0 else "short"
        for lineno, line in seg["lines"]:
            row.line_issues += lint_line(lineno, line)
        if timeline:
            extra, length = quiet_timeline[i - 1]
            said = quiet_spokens[i - 1]
            bare = holds(seg)[0]
            gaps = max(len(plans[i - 1]) - 1, 0)
            if bare:   # as the render lays it: the holds, and past the limit the breaks (draft.held_quiet)
                extras, share = held_quiet(plans[i - 1], length - said, limit)
                quiet = silences(plans[i - 1], extras, share, 0.0)
            else:
                quiet = silences(plans[i - 1], extra, 0.0, max(length - said - extra * gaps, 0.0))
        else:
            quiet = silences(plans[i - 1])
        for secs, before in quiet:
            if secs > limit + 0.05:
                row.quiets.append((secs, before))
                where = f"after \"{' '.join(before.split()[:6])}...\"" if before else "at the segment's start"
                # the segment named, since a fix is an edit by its number, and the bare [hold] named when it's the
                # cause: a writer told only the words before it missed it twice and rewrote the draft (0.50.2's loop)
                row.clip_issues.append(
                    f"  #{i} {seg['label']}: {secs:.0f}s of silence {where}; a listener with no screen hears more than "
                    f"{limit:.0f}s as a dropped earbud. "
                    + ("Its bare [hold] takes the segment's spare time: coach through it (a cue, the breath, how many "
                       "are left) or give the segment fewer seconds" if holds(seg)[0] else
                       "Coach through it (a cue, the breath, how many are left) in holds of a few seconds, or give "
                       "the segment fewer seconds"))
        if timeline:   # a time said in words is checked against the layout the render will give it
            extra, length = timeline[i - 1]
            lead = CHIME_SECONDS if i > 1 and chime else 0.0
            if holds(seg)[0]:
                extras, share = held_quiet(plans[i - 1], length - spokens[i - 1], limit)
            else:
                extras, share = extra, 0.0
            row.times = time_said(seg, plans[i - 1], voice, rate, lead, extras, share, length)
            row.soft += time_checks(i, seg, row.times)
            row.soft += side_checks(i, seg, plans[i - 1], voice, rate, lead, extras, share, length)
        has_cues = bool(voice and voice.get("cues"))
        for para in plans[i - 1]:
            for text, _ in para:
                if is_mark(text):
                    problem = mark_problem(text, voice)
                    if problem:
                        row.clip_issues.append("  " + problem)
                    continue
                if not spoken(text):
                    continue
                word = " ".join(WORD_RE.findall(text)).lower()
                row.clip_issues += filter(None, [short_clip(
                    text, "" if not has_cues else f", or play the coach's recorded cue: [cue {word}]"
                    if word in CUE_NAMES else ", or a recorded cue ([cue rest])")])
        if has_cues:   # a countdown in words, outside a [story] ("ten, nine, eight, liftoff" in one is the story's)
            for piece in MARK_RE.sub("\x00", story_split(seg)[0]).split("\x00"):
                run = written_countdown(piece)
                if run:
                    row.clip_issues.append(
                        f"  \"{run}\" counts down in words, which a voice rushes; use [count N] or [count N go], "
                        "which plays the coach's recorded numbers a second apart (a short count into a cue the coach says "
                        "in its own voice)")
                    break
        rows.append(row)
    if voice and headroom:
        total_tolerance = max(total_tolerance - (LINT_HEADROOM if exact else LINT_HEADROOM_ESTIMATED), 0.0)
    report = Report(rows, strict, guide_wpm, voice, rate, exact,
                    total_tolerance=total_tolerance, word_wpm=wpm)
    if voice:
        report.price((t if not is_mark(t) else counts.in_words(t, voice)
                      for seg in counts.inlined(segments, voice) for para in plan(seg) for t, _ in para
                      if spoken(t) or is_mark(t)), max_chars)
        report.predicted = sum(length for _, length in timeline)
    return report


# A time said in words ("fifteen seconds left", "twenty down", "halfway") must be true when it's heard: with no screen,
# the listener's only clock is the coach. A draft that said "twenty-two seconds down", "fifteen left" and "ten left"
# within a few seconds of each other (2026-11-22) had each line placed by its words, not by the time. The lint lays
# the segment out as the render will and refuses a time check further off than this many seconds, or this share of it.
TIME_SLACK = (4.0, 0.3)
_UNITS = ("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
          "seventeen eighteen nineteen").split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_NUM = (r"(?:(?:" + "|".join(_TENS) + r")(?:[- ](?:" + "|".join(_UNITS[:9]) + r"))?|"
        + "|".join(sorted(_UNITS, key=len, reverse=True)) + r")")
TIME_LEFT = re.compile(r"\b(?:(?:last|final) (?P<a>" + _NUM + r") seconds?|(?P<b>" + _NUM
                       + r") (?:more )?seconds? (?:of \w+ )?(?:left|to go|remaining|more)|(?P<c>" + _NUM
                       + r") more seconds?|(?P<m>a|one|" + _NUM + r") (?:more )?minutes? (?:left|to go|remaining))\b",
                       re.IGNORECASE)
TIME_DONE = re.compile(r"\b(?P<a>" + _NUM + r") seconds? (?:down|done|gone|in|behind you)(?=\s*(?:[,.!;:]|$|now\b|"
                       r"already\b|and\b))", re.IGNORECASE)
# times said some other way, for host_time alone
TIME_AWAY = re.compile(r"\b(?:in (?:about |just )?(?P<a>" + _NUM + r") seconds?|" + _NUM + r" more minutes?|"
                       r"few (?:more seconds?|seconds? (?:left|to go))|half a minute (?:left|to go)|"
                       r"half ?way through (?:(?:the|this|that|your) )?(?:set|one|interval|minute|hold|effort|side|round))\b",
                       re.IGNORECASE)
TIME_BARE = re.compile(   # "fifteen left", "ten to go", never "ten left, ten right", "ten left leg" or what's in the tank
    r"\b(?P<a>" + _NUM + r") (?:(?:more )?to go\b|left\b(?! (?:in|arms?|legs?|sides?|hands?|foot|feet|knees?)\b)"
    r"(?!\W+(?:\w+ ){0,2}right\b))", re.IGNORECASE)
TIME_SHARE = re.compile(r"\b(?:(?:last|final) minute|half (?:of )?(?:the|your|that|this) (?:time|set|interval|work|minute)"
                        r"(?: is|'s|’s)? (?:gone|done|down|over|left|to go|behind you))\b", re.IGNORECASE)
TIME_ALONE = re.compile(r"(?:^|[.,;:!?])\s*(?P<said>(?:(?:and|just|only|about) )*(?P<a>" + _NUM + r") seconds(?: now)?)"
                        r"\s*(?=$|[.,;:!?])", re.IGNORECASE)
HALFWAY = re.compile(r"\bhalf ?way\b(?! through (?!(?:the |this )?(?:set|one|interval|minute|hold|effort)\b))"
                     r"(?! (?:through|done with) )", re.IGNORECASE)
STARTS_WORK = re.compile(r"\[(?:count\s+\d+\s+|cue\s+)(?:go|switch(?:\s+sides)?)\s*\]|^\W*(?:and\s+)?(?:go|switch"
                         r"(?:\s+sides)?)\b", re.IGNORECASE)
GOES = re.compile(r"\b(?:and )?go\W*$", re.IGNORECASE)   # "Roll onto your right side, and go."
ENDS_WORK = re.compile(r"\b(?:rest|stop|switch(?: sides)?)\W*$", re.IGNORECASE)   # "Last one, push it up, and rest."


def _number(word):
    """Seconds in a number word ("fifteen", "twenty-two", "twenty two")."""
    word = word.lower().replace("-", " ").split()
    if word[0] in ("a", "one") and len(word) == 1:
        return 1
    total = 0
    for w in word:
        total += (_TENS.index(w) + 2) * 10 if w in _TENS else _UNITS.index(w) + 1
    return total


def host_time(text, alone=False):
    """The first time a block draft's line says ("ten seconds left", "halfway"), or None. There code says the time where
    it's true (blocks.tidy takes the host's out). A tempo ("three seconds down", "in two seconds") and a
    place on the way ("halfway down") are neither. `alone`: a clause of only seconds ("five seconds.") is one too, as it
    is in work, where it can't be the dose of a set still to come."""
    for rx in (TIME_LEFT, TIME_DONE, TIME_AWAY, TIME_BARE, TIME_SHARE, HALFWAY, *([TIME_ALONE] if alone else [])):
        for m in rx.finditer(text):
            if rx in (TIME_DONE, TIME_AWAY, TIME_BARE, TIME_ALONE) and m["a"] and _number(m["a"]) < 5:
                continue
            if rx is HALFWAY and re.match(r"\s+(?:up|down|between|to|across|out|back|along)\b", text[m.end():], re.I):
                continue
            return m["said"] if rx is TIME_ALONE else m.group(0)
    return None


def _anchor(text):
    """'start' for a go or switch (the work starts after it), 'end' for any other cue or a count (what the time
    left runs down to), or None. A short spoken line counts too ("And rest.", "Switch sides, go.")."""
    if is_mark(text):
        if STARTS_WORK.search(text):
            return "start"
        return "end" if (count_of(text) or cue_of(text)) else None
    if spoken(text) and len(WORD_RE.findall(text)) <= 4:
        if STARTS_WORK.search(text):
            return "start"
        if re.search(r"\b(?:rest|stop|switch|time)\b", text, re.IGNORECASE):
            return "end"
    if spoken(text) and GOES.search(text):
        return "start"
    if spoken(text) and ENDS_WORK.search(text):
        return "end"
    return None


def _clocked(paras, voice, rate, lead, extra, share):
    """[(text, start, stop)] for each span of a segment, on its clock as the render lays it out."""
    from voices import clip_seconds
    items, t = [], lead
    for j, para in enumerate(paras):
        if j:
            t += PARAGRAPH_GAP + (extra[j - 1] if isinstance(extra, (list, tuple)) else extra)
        for text, pause in para:
            d = (clip_seconds(text, voice, rate) if spoken(text) else CHIME_SECONDS if text == CHIME else
                 mark_seconds(text, voice, rate) if is_mark(text) else 0.0)
            items.append((text, t, t + d))
            t += d + (share if text == HOLD and not pause else 0.0) + pause
    return items


# The two sides of a timed set that switches must last about the same: a stretch told its whole story on the first
# side, which then ran about three times the second (2026-11-30). Further apart than this many seconds, or this share
# of the longer side, is refused.
SIDE_SLACK = (6.0, 0.25)
SWITCH_MARK = re.compile(r"\[(?:count\s+\d+\s+|cue\s+)switch(?:\s+sides)?\s*\]", re.IGNORECASE)
GO_MARK = re.compile(r"\[(?:count\s+\d+\s+|cue\s+)go\s*\]", re.IGNORECASE)
# A switch said in words, as a clause of its own: "Switch sides, and go.", "Ease out of it, and switch, left ankle
# over the right knee.", "Hands down, and switch sides now." Only the cue word the engine records ("switch", "switch
# sides"), never "swap" or "the other side", which alternating sets say every rep, nor "switch to" a movement.
SPOKEN_SWITCH = re.compile(r"(?:^|(?<=[.!?,;:]))\s*(?:(?:and|now|then)\s+)?switch(?:\s+sides)?(?:\s+now)?\s*"
                           r"(?=[.!?,;:]|$)", re.IGNORECASE)
# A go said in words, as a clause of its own ("And go.", "Roll onto your right side, and go."), and a rest or a stop
# ("Last one, push it up, and rest."): "let it go" or "the arm rests" are no cue.
SPOKEN_GO = re.compile(r"(?:^|(?<=[.!?,;:]))\s*(?:(?:and|now|then|ready)\s+)?go\s*(?=[.!?,;:]|$)", re.IGNORECASE)
SPOKEN_END = re.compile(r"(?:^|(?<=[.!?,;:]))\s*(?:(?:and|now|then)\s+)?(?:rest|stop)\s*(?=[.!?,;:]|$)",
                        re.IGNORECASE)


def _side_events(seg, items):
    """[(kind, seconds, said in words)] for a segment's clocked spans, in order: "go" where work starts, "switch"
    where the sides change, "end" where the work stops, each at the moment it's heard (a mark's end; a clause said
    in words at its place in the clip, as time_checks places a time said). A spoken clause counts only when its
    sentence is the coaching's, outside a [story] (a story may say "and stop,"), and a spoken switch beside a
    switch's count or cue is that one switch."""
    coaching = " ".join(story_split(seg)[0].split()).lower()
    events = []
    for k, (text, start, stop) in enumerate(items):
        if is_mark(text):
            if SWITCH_MARK.fullmatch(text.strip()):
                events.append(("switch", stop, False))
            elif GO_MARK.fullmatch(text.strip()):
                events.append(("go", stop, False))
            elif count_of(text) or cue_of(text):
                events.append(("end", stop, False))
            continue
        if not spoken(text):
            continue
        found = []
        for kind, rx in (("switch", SPOKEN_SWITCH), ("go", SPOKEN_GO), ("end", SPOKEN_END)):
            for m in rx.finditer(text):
                if m.group(0).strip():
                    found.append((m.end(), kind, m))
        for at, kind, m in sorted(found, key=lambda f: f[0]):
            # the whole sentence holding the clause must be the coaching's, so a story's "and stop," isn't the
            # listener's (a bare "go" or "stop" is in nearly any coaching)
            began = max(text.rfind(c, 0, m.start()) for c in ".!?") + 1
            ended = min((x for x in (text.find(c, m.end()) for c in ".!?") if x >= 0), default=len(text))
            sentence = " ".join(text[began:ended].split()).lower()
            if not sentence or not re.search(r"(?<!\w)" + re.escape(sentence) + r"(?!\w)", coaching):
                continue
            if kind == "switch" and any(SWITCH_MARK.fullmatch(items[j][0].strip())
                                        for j in (k - 1, k + 1) if 0 <= j < len(items) and is_mark(items[j][0])):
                continue   # "Switch sides. [count 3 switch sides]": the mark is the switch
            events.append((kind, start + (stop - start) * at / max(len(text), 1), True))
    return events


def side_checks(i, seg, paras, voice, rate, lead, extra, share, end):
    """[issue] for a timed set whose sides, as the render lays them out, run unequal: from its go (or the switch
    before) to its switch, against from the switch (or the go after it, when the switch is said in words or the go
    comes within SIDE_SLACK's seconds: "Switch sides, and go.", "Switch sides. [count 3 go]") to what comes next, a go, switch or end, said or a count or cue (or the
    segment's end). A switch, go or rest counts as a mark ([count 3 switch sides]) or as a clause said in words ("and
    switch,"). A set with no go before its switch isn't read: its first side has no start the listener hears.

    A counted set isn't read either: _reps times each [reps N] stretch as a whole, at the listener's pace, never one
    side against the other, so a [reps N] for each side is held to its reps, while one [reps N] spanning both sides
    (both counted) isn't split here; a segment with any [reps] is skipped."""
    if rep_stretches(seg):
        return []
    events = _side_events(seg, _clocked(paras, voice, rate, lead, extra, share))
    issues = []
    for n, (kind, at, said) in enumerate(events):
        if kind != "switch":
            continue
        go = next((t for k, t, _ in reversed(events[:n]) if k in ("go", "switch")), None)
        if go is None:
            continue
        after = events[n + 1:]
        began = at
        if after and after[0][0] == "go" and (said or after[0][1] - at <= SIDE_SLACK[0]):
            # "Switch sides, and go.", "[count 3 switch sides] Other knee down, and go.": side two starts at its go
            began, after = after[0][1], after[1:]
        ends = after[0][1] if after else end
        first, second = at - go, ends - began
        longer = max(first, second)
        if abs(first - second) > max(SIDE_SLACK[0], SIDE_SLACK[1] * longer):
            issues.append(
                f"  #{i} {seg['label']}: the sides run {first:.0f} s and {second:.0f} s, as the render lays them out; "
                "both sides of a set get the same time. Move words across the switch (a story told half on each "
                "side, each half in its own [story] ... [/story]) or give the shorter side its cues and fixed holds "
                "([hold 5s]), so each runs about the same")
    return issues


def time_said(seg, paras, voice, rate, lead, extra, share, end):
    """Each time said in words outside a [story] that the segment, as the render lays it out, makes untrue: "N
    seconds left" (or "last N seconds") measured to the next cue or count (or the segment's end), "N seconds
    down" from the last go or switch (or the segment's start), "halfway" between the two. `extra` is the break
    each paragraph break adds (one number or a list), `share` each bare hold's seconds, `end` the segment's
    laid-out length. Each is {"kind" (left, done or half), "said", "got" and "want" in seconds, "slack", "work"
    (the seconds from the go to the next cue, None before any go), "cue" (whether a cue or count follows, not the
    segment's end) and "marked" (whether that cue is a marker)}."""
    items = _clocked(paras, voice, rate, lead, extra, share)
    coaching = " ".join(story_split(seg)[0].split()).lower()
    reps = bool(rep_stretches(seg))
    found = []
    nth: dict = {}   # each time said's place among the segment's times said in the same words, for retime
    for k, (text, start, stop) in enumerate(items):
        if not spoken(text):
            continue
        for kind, rx in (("left", TIME_LEFT), ("done", TIME_DONE), ("half", HALFWAY)):
            for m in rx.finditer(text):
                said = " ".join(m.group(0).split()).lower()
                if said not in coaching:
                    continue   # a story's clock ("ten seconds left in the game"), not the listener's
                n = nth.get(m.group(0), 0)
                nth[m.group(0)] = n + 1
                at = start + (stop - start) * m.end() / max(len(text), 1)
                began = max((e for x, _, e in items[:k] if _anchor(x) == "start"), default=None)
                after = next(((x, b, e) for x, b, e in items[k + 1:] if _anchor(x)), None)
                ends = end if after is None else after[1] if not count_of(after[0]) else after[2]
                if kind != "left" and (began is None or reps):
                    continue   # before any go it's a tempo ("three seconds down") or the session's; in reps, theirs
                if kind == "half":
                    want, got = (ends - began) / 2, at - began
                    slack = max(TIME_SLACK[0], 0.2 * (ends - began))
                else:
                    word = next(g for g in m.groups() if g)
                    want = _number(word) * (60 if m.groupdict().get("m") else 1)
                    if kind == "done" and want < 5:
                        continue   # a tempo said in the work ("three seconds down, one up")
                    got = ends - at if kind == "left" else at - began
                    slack = max(TIME_SLACK[0], TIME_SLACK[1] * want)
                if abs(got - want) > slack:
                    found.append({"kind": kind, "said": m.group(0), "nth": n, "got": got, "want": want, "slack": slack,
                                  "work": None if began is None else ends - began, "cue": ends < end,
                                  "marked": after is not None and is_mark(after[0])})
    return found


def time_checks(i, seg, found):
    """[issue] for each time said that isn't true where it's heard (`found`, from time_said)."""
    issues = []
    for f in found:
        if f["kind"] == "half":
            what = f"\"{f['said']}\" comes {f['got']:.0f} s into {f['work']:.0f} s of work"
        elif f["kind"] == "left":
            what = (f"\"{f['said']}\" comes about {f['got']:.0f} s before "
                    + ("the next cue" if f["cue"] else "the segment ends"))
        else:
            what = f"\"{f['said']}\" comes about {f['got']:.0f} s after the go"
        fix = ("after it, only short cues and fixed holds ([hold 5s]) up to the cue, about its seconds "
               "in all, with the segment's bare [hold] before the time check, never after it"
               if f["kind"] == "left" else
               "the talk and fixed holds ([hold 5s]) between the go and it fill that time")
        issues.append(
            f"  #{i} {seg['label']}: {what}, as the render lays it out; a listener with no screen takes "
            f"the coach's word for the time. Put the time check where it's true ({fix}), or say no "
            "number (\"keep it going\")")
    return issues


REPS_SLACK = (4.0, 0.25)   # a set's lines may miss its reps' time by this many seconds, or this share of it
# what starts a set's reps: a go (or a switch, for the second side), as a count's cue, a recorded cue or a word.
# A skeleton's "[reps 8] [count 3 go]", or a go left at the end of the segment before, gave the reps no time and
# no start, and the lint timed nothing (0.70.1)
STARTS_REPS = re.compile(r"\[(?:count\s+\d+\s+|cue\s+)(?:go|switch(?:\s+sides)?)\s*\]|\b(?:go|switch)\b", re.IGNORECASE)


def _unparted_pauses(seg, paras):
    """The seconds a wordless segment's pauses lose by running together: each [pause] alone (capped at PAUSE_MAX)
    and each fixed hold, less what its plan gives them."""
    alone = 0.0
    for p in paragraphs(seg["lines"]):
        for m in MARK_RE.finditer(p):
            got = PAUSE_RE.fullmatch(m.group(0)) or HOLD_RE.fullmatch(m.group(0))
            if not got or (HOLD_RE.fullmatch(m.group(0)) and not got.group(1)):
                continue
            num, unit = got.group(1), (got.group(2) or "s").lower()
            secs = PAUSE_DEFAULT if num is None else float(num) / (1 if unit == "s" else 1000)
            alone += min(secs, PAUSE_MAX) if PAUSE_RE.fullmatch(m.group(0)) else secs
    return max(alone - sum(pause for para in paras for _, pause in para), 0.0)


def _reps(i, seg, voice, rate, rep_timer, limit):
    """(seconds of quiet its sets still owe, [issue], [(seconds of cues, note)]) for a segment's [reps N] markers: each stretch's
    time is N times the movement's seconds a rep. Its cues fill about REPS_TALK of it, so the rest leaves the
    word budget, less any holds, pauses and counts already written inside it (so the budget holds steady as
    the skeleton fills). Once the stretch has words, its predicted length must land near the reps' time."""
    owed, issues, notes = 0.0, [], []
    where = f"#{i} {seg['label']}"
    for n, raw, before, after in rep_stretches(seg):
        if n is None or n < 1:
            issues.append(f"  {where}: {raw}: write [reps N], N a numeral, the reps that follow it (both sides "
                          "counted, [reps twenty] as [reps 20])")
            continue
        if not STARTS_REPS.search(before):
            late = any(STARTS_REPS.search(t) for t, _ in after)
            issues.append(f"  {where}: {raw} " + ("comes before the set's go, so the reps get no time: put it right "
                          f"after the go ([count 3 go] {raw})" if late else
                          f"has no go before it in this segment: each set starts with its own go, in its own "
                          f"segment, right before its reps ([count 3 go] {raw})"))
            continue
        if rep_timer is None:
            continue
        per, name = rep_timer(seg["label"], before)
        if per is None:
            issues.append(f"  {where}: {raw}: {name}")
            continue
        need = n * per
        inside = sum(pause for _, pause in after)
        if voice:
            inside += sum(mark_seconds(t, voice, rate) for t, _ in after if is_mark(t))
        owed += max(need * (1 - REPS_TALK) - inside, 0.0)
        notes.append((need * REPS_TALK, f"      {raw}: {n} reps of {name} take about {need:.0f} s, cues about "
                                         f"{need * REPS_TALK:.0f} s of it, quiet between them the rest"))
        if any(t == HOLD and not pause for t, pause in after):
            issues.append(f"  {where}: a bare [hold] after {raw}: the reps set that stretch's time, so give its "
                          "quiet in holds of a few seconds ([hold 3s]) between the cues")
            continue
        if not (voice and any(spoken(t) for t, _ in after)):
            continue   # a skeleton's set: its time is in the budget
        said = spoken_seconds(seg, voice, 0.0, rate, [after])
        slack = max(REPS_SLACK[0], REPS_SLACK[1] * need)
        if said < need - slack:
            issues.append(f"  {where}: {n} reps of {name} take about {need:.0f} s ({n} at {per:g} s), and the "
                          f"lines after {raw} fill {said:.0f} s: add about {need - said:.0f} s, as holds of at most "
                          f"{limit:.0f} s between short cues ([hold 3s]) or a cue more")
        elif said > need + slack:
            issues.append(f"  {where}: {n} reps of {name} take about {need:.0f} s ({n} at {per:g} s), and the "
                          f"lines after {raw} fill {said:.0f} s: cut about {said - need:.0f} s of cues or holds, "
                          f"or move the setup before {raw}")
    return owed, issues, notes


def sample_wpm(voice, rate=None):
    """Words a minute `voice` speaks a sample of coaching at (knowledge/pace-sample.draft.txt: a welcome, a set's
    cues, a rest and a story, as drafts mix them), as the lint lays it: each clip with its trimmed edges, and the
    least break between paragraphs; holds, pauses and chimes take their own seconds. The brief's Talk to time
    rate, and a skeleton's guide rate (a draft with no words yet gives nothing to measure). The smoke test's
    seated coaching, which measures a coach's pace from real takes, read about four percent slower than the
    drafts writers write (2026-11-02, fifteen drafts, three coaches)."""
    import draft
    import paths
    from voices import clip_seconds, pace
    if rate is None:
        rate = pace(voice)[0]
    with open(paths.PACE_SAMPLE, encoding="utf-8") as f:
        plans = [draft.plan(seg) for seg in draft.parse(f.read())]
    texts = [t for paras in plans for para in paras for t, _ in para if spoken(t)]
    seconds = sum(clip_seconds(t, voice, rate) for t in texts) \
        + PARAGRAPH_GAP * sum(max(len(paras) - 1, 0) for paras in plans)
    return sum(len(t.split()) for t in texts) / seconds * 60


def unfinished_report(report):
    """The report for a draft not written through yet: a skeleton (its segments and markers, no words), or one with
    segments still empty. Each segment's word budget at the voice's rate, around its counts, holds, pauses and
    chimes, the words it holds so far and what's left to write, so the words are written to the clock rather
    than fitted to it after."""
    empty = [r for r in report.rows if r.empty]
    who = f" with {report.voice['name']}" if report.voice else ""
    head = (f"Skeleton: {len(report.rows)} segments, {report.total_seconds:.0f} s." if not report.total_words
            else f"Unfinished: {len(empty)} of {len(report.rows)} segments have no words yet, {report.total_seconds:.0f} s.")
    out = [head + f" Word budgets{who} (about {report.wpm:.0f} words a minute, around each segment's counts, holds, "
           "pauses, chimes and reps):", f"{'#':>3} {'secs':>5} {'budget':>6} {'words':>5} {'to write':>8}  label"]
    for r in report.rows:
        out.append(f"{r.index:>3} {r.seconds:>5} {r.guide:>6} {r.words:>5} {max(r.guide - r.words, 0):>8}  {r.label}")
        out += r.reps
        out += r.clip_issues + r.line_issues if r.words else r.rep_issues
    left = sum(max(r.guide - r.words, 0) for r in report.rows)
    out.append(f"About {left:,} words still to write. Every segment to its budget; the draft builds once every "
               "segment has words.")
    return out


def words_to_plan(report):
    """How many words would land the draft on plan, and where: the segments furthest off their guide, each with
    its share, so one edit gets there (drafts lengthened "a little" at a time took four passes)."""
    drift = report.drift or 0.0
    need = round(abs(drift) * report.total_seconds * report.wpm / 60)
    short = drift < 0
    gaps = sorted(((r.guide - r.words) if short else (r.words - r.guide), r.index) for r in report.rows)
    shares, left = [], need
    for gap, index in reversed(gaps):
        if left <= 0 or gap < 5:
            break
        take = min(gap, left)
        shares.append(f"#{index} {'+' if short else '-'}{take}")
        left -= take
    where = ", ".join(shares) if shares else "spread across the segments"
    return (f"To land on plan, {'add' if short else 'cut'} about {need} words in one edit: {where}"
            + (f" (and about {left} more wherever a segment has room)" if left > 10 and shares else ""))


def block_report(report):
    """A block draft's report: each block's words against its limit, and what's wrong with it."""
    out = [f"{'#':>3} {'secs':>5} {'words':>5} {'limit':>5}  label"]
    for r in report.rows:
        out.append(f"{r.index:>3} {r.seconds:>5} {r.words:>5} {r.guide:>5}  {r.label}"
                   + (f"  (and {r.extra} in extras)" if r.extra else ""))
        out += r.clip_issues + [SOFT + x.lstrip() for x in r.soft] + r.line_issues
    out += report.notes
    out.append(f"\nLasts {report.total_seconds // 60}:{report.total_seconds % 60:02d}, the sum of its blocks | "
               f"{report.total_words} words, at about {report.wpm:.0f} a minute with {report.voice['name']}"
               + ("" if report.exact else " (estimated until its first render)"))
    if report.sent is not None:
        out[-1] += f"\nSends {report.sent:,} characters to the voice service"
    return out


def render_report(report):
    """The lint's printed table and summary, as lines; the budgets while any segment has no words yet."""
    if any(r.empty for r in report.rows):
        return unfinished_report(report)
    if report.blocks:
        return block_report(report)
    out = []
    voice = report.voice
    if voice:
        out.append(f"{'#':>3} {'secs':>5} {'words':>5} {'guide':>5} {'spoken':>6} {'fill':>5}  label")
    else:
        out.append(f"{'#':>3} {'secs':>5} {'target':>6} {'words':>5} {'diff':>6}  label")
    for r in report.rows:
        if voice:
            # with the total in range a segment off its slot is only a note: only the total is held to plan, and a
            # writer told to "trim it" spends a full pass on segments that needed nothing
            fix = report.strict or report.total_off
            flag = (f"  <-- runs {r.spoken - r.seconds:.1f}s long{'; trim it' if fix else ''}" if r.flag == "long" else
                    f"  <-- ends {r.seconds - r.spoken:.1f}s early{'; add a little' if fix else ''}"
                    if r.flag == "short" else
                    f"  ({r.quiet:.0f}s silent at its bare holds)" if r.quiet >= HELD_QUIET else "")
            out.append(f"{r.index:>3} {r.seconds:>5} {r.words:>5} {r.guide:>5} {r.spoken:>6.1f} "
                       f"{r.fill:>5.0%}  {r.label}{flag}")
            out += r.clip_issues + [SOFT + x.lstrip() for x in r.soft]
        else:
            flag = "  <-- too long" if r.flag == "long" else "  <-- too short" if r.flag == "short" else ""
            out.append(f"{r.index:>3} {r.seconds:>5} {r.guide:>6} {r.words:>5} {r.diff:>+6.0%}  {r.label}{flag}")
            out += r.clip_issues
        out += r.line_issues
    out += report.notes

    summary = f"\nPlanned {report.total_seconds / 60:.1f} min | {report.total_words} words"
    if voice:
        summary += (f" | {report.total_spoken / 60:.1f} min of talk, counts and fixed holds predicted with {voice['name']} "
                    f"({report.pace:.2f} chars/s{'' if report.exact else ', estimated until its first render'})")
        drift = report.drift or 0.0
        summary += (f"\nPredicted length {report.predicted / 60:.1f} min, {drift:+.1%} of plan "
                    f"(within {report.total_tolerance:.1%} is fine: the lint aims inside the render's limit, "
                    "leaving room for the voice)")
        if report.total_off:
            summary += ("  <-- too " + ("long: trim words" if drift > 0 else "short: add words")
                        + " in the segments furthest off")
            summary += "\n" + words_to_plan(report)
        summary += (f"\n{voice['name']} speaks this draft's words at about {report.wpm:.0f} a minute; the guide "
                    f"column is the words that fill each segment at that rate, around its holds, counts and chimes")
        if report.sent is not None:
            summary += f"\nSends {report.sent:,} characters to the voice service"
    else:
        summary += f" | estimated {report.total_words / report.word_wpm:.1f} min at {report.word_wpm:g} wpm"
    out.append(summary)

    flagged = sum(bool(r.flag) for r in report.rows)
    if flagged:
        out.append(f"{flagged} segment(s) far off their slots"
                   + (" (counted as issues: strict)" if report.strict else
                      "; the total is off, so the fix goes there first" if report.total_off else
                      "; not blocking: the total is within its limit, so leave them as they are"))
    return out


def export_text(segments):
    """The clean transcript: paragraphs with markers stripped, and counts and cues as the words they say."""
    def said(p):
        return " ".join(mark_words(t) if is_mark(t) and not mark_issue(t) else MARK_RE.sub(" ", t)
                        for t, _ in spans(p))
    paras = [re.sub(r"\s{2,}", " ", said(p)).strip()
             for seg in segments for p in paragraphs(seg["lines"])]
    return "\n\n".join(p for p in paras if p) + "\n", len([p for p in paras if p])
