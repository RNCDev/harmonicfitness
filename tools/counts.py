"""A coach's recorded counts and cues: what a draft's [count 5 go] and [cue rest] play.

A shipped coach keeps them in cues/ in its folder: one WAV per number (ten.wav ... one.wav) and per cue
(go.wav, switch-sides.wav ...), 24 kHz mono 16-bit, already leveled, and cues.toml listing each one's words
and seed (tools/coachmaker/cues.py makes them once, by ear). The lint reads each WAV's length and the render
its audio, and both lay them out by draft.mark_pieces, so the prediction is exact. A coach without recorded counts
(a web coach) says the same count in words instead, as one spoken line (in_words), and so does every coach for a
short count into a cue ("Three, two, one, go.", SPOKEN_MAX): said in the coach's own speaking voice it carries on
from the line before it, where the recorded numbers, a second apart at another pace, sounded pasted in (three
blind listening tests, three coaches, 2026-12-05). Such a line is rendered and heard by the take check like any
other; a longer countdown and a cue alone stay recorded, on the beat.

A block draft (tools/blocks.py) counts into each cue a second a word, so it needs each word as a clip of its own
(words_pcm): the coach's recorded ones, or one spoken take cut into its words (split_spoken), by voices.COUNT_SOURCE.
"""
import functools
import math
import os
import re
import tomllib
import wave

import audio
import blocks
import draft
import errors
import paths
import verify
import voices

FILE = "cues.toml"

# The words a block's count and cues are made of, and the lines a spoken set of them is taken from: all six from one
# source, so they match. "Rest," ends on a comma, as the recorded cue does (tools/coachmaker/cues.py).
WORDS = ("three", "two", "one", "go", "rest", "switch")
TAKES = {"go": "Three, two, one, go.", "rest": "Three, two, one, rest,", "switch": "Three, two, one, switch."}
SEEDS = (42, 43, 44, 45)   # takes tried for each line; on a web voice every one is billed
WORD_GAP = 0.08    # seconds: a shorter quiet is a stop inside a word ("switch"), never the break between two
GAP_CLEAR = 1.3    # each break between words is at least this many times any other quiet in the take
SOFT_DB = -55.0    # a word's soft start and ending ("three", "rest") are still the word down to here
SOFT_REACH = 0.08  # seconds a word reaches into them
MARGIN = 0.03      # seconds kept around each word
MIN_WORD = 0.15    # seconds: anything shorter is a click, not a word
# Words cut right come out alike, and so do the breaks between them. When two run together, a stop inside another word
# passes for a break, leaving one long piece beside two fragments. Over 99 takes (Phonon and Qwen, 2026-12-26) right
# cuts reached 2.07 in pieces and 3.1 in breaks; with a break taken out of them, wrong cuts were 2.9 and up in pieces.
PIECE_ALIKE = 2.3  # the longest piece is at most this many times the shortest
BREAK_ALIKE = 3.5  # and the longest break at most this many times the shortest


def folder(coach_folder):
    """The cues/ folder in a coach's own folder, or None when it has no recorded counts."""
    d = os.path.join(os.path.abspath(coach_folder), "cues")
    return d if os.path.isfile(os.path.join(d, FILE)) else None


@functools.lru_cache(maxsize=16)
def table(where):
    """{clip name: (wav path, seconds)} for the clips cues.toml lists and the folder holds; names as a draft says
    them ("three", "switch sides")."""
    with open(os.path.join(where, FILE), "rb") as f:
        data = tomllib.load(f)
    out = {}
    for kind in ("count", "cue"):
        for key, row in data.get(kind, {}).items():
            name = key.replace("_", " ")
            path = os.path.join(where, row.get("file") or key + ".wav")
            if os.path.isfile(path):
                with wave.open(path, "rb") as w:   # the file's own length, so the lint matches the render exactly
                    out[name] = (path, w.getnframes() / w.getframerate())
    return out


SPOKEN_MAX = 3   # a count into a cue this short is said in words by every coach ("Three, two, one, go.")
SPOKEN_PIECE = 0.7   # seconds a piece of one, until this voice's own is measured (voices.beat): 0.55 to 0.77 by coach


def spoken_count(text):
    """True for a well-formed count of at most SPOKEN_MAX into a cue: every coach says it in words."""
    got = draft.count_of(text)
    return bool(got) and not draft.mark_issue(text) and got[1] is not None and got[0] <= SPOKEN_MAX


def in_words(text, voice):
    """What the coach says for a well-formed count or cue as one spoken clip ("Three, two, one, go."), so one draft
    works with every coach: a coach without recorded counts says every one, a coach with them a short count into a
    cue (spoken_count). None when the coach plays its clips."""
    if draft.mark_issue(text):
        return None
    if voice and voice.get("cues") and not spoken_count(text):
        return None
    return draft.mark_words(text)


# a count with words before it in its line; the words stop at any marker
AFTER_WORDS = re.compile(r"(?P<words>[^\s\[\]][^\[\]]*?)\s*(?P<count>" + draft.COUNT_RE.pattern + ")", re.IGNORECASE)


def inlined(segments, voice):
    """`segments` as the site's web voices speak them (paths.SITE_VOICE): a count said in words goes in one request with
    the words before it in its line, since a request starts its intonation from nothing and "Three, two, one, go." sent
    alone sounded like another recording (by ear, 2026-12-26). What follows the count stays its own clip, as written.
    The draft and the lint keep the marker; any other voice's segments come back as they are."""
    if not (paths.SITE_VOICE and voice and voice.get("backend") == "cloud"):
        return segments

    def said(m):
        words = in_words("[" + " ".join(m["count"].strip()[1:-1].lower().split()) + "]", voice)
        return f"{m['words']} {words} [pause 0s]" if words else m.group(0)
    return [dict(seg, lines=[(n, AFTER_WORDS.sub(said, line)) for n, line in seg["lines"]]) for seg in segments]


def missing(text, voice):
    """The clips a well-formed count or cue needs that the coach doesn't have (all of them without a cues/)."""
    names = [name for name, _ in draft.mark_pieces(text)]
    got = table(voice["cues"]) if voice.get("cues") else {}
    return [n for n in names if n not in got]


def seconds(text, voice):
    """How long a well-formed count or cue plays, as pcm() lays it out."""
    got = table(voice["cues"])
    return sum(max(beat, got[name][1]) if beat else got[name][1] for name, beat in draft.mark_pieces(text))


def _pcm(path):
    with wave.open(path, "rb") as w:
        if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, 24000):
            raise errors.CoachError(f"{path}: a count or cue clip must be 24 kHz mono 16-bit")
        return w.readframes(w.getnframes())


def pcm(text, voice):
    """The audio of a count or cue: each number padded to the beat, so the next starts on it."""
    if not voice.get("cues"):
        raise errors.CoachError(f"{voice.get('name', 'This coach')} has no recorded counts: write {text} out in words.")
    got = table(voice["cues"])
    out = bytearray()
    for name, beat in draft.mark_pieces(text):
        clip = _pcm(got[name][0])
        out += clip
        if beat:
            out += bytes(max(int(round(beat * 24000)) * 2 - len(clip), 0))
    return bytes(out)


def split_spoken(pcm, n):
    """The `n` words of one spoken take, each trimmed, cut at its n - 1 longest quiets. Raises errors.CoachError
    unless those stand clearly apart from every other quiet in it, the breaks and the pieces are each much alike, and
    each piece is long enough to be a word."""
    wrong = errors.CoachError(f"Couldn't find {n} separate words in a spoken take.")
    db = verify.frame_db(pcm)
    frame = verify.FRAME / verify.SR
    loud = [k for k, level in enumerate(db) if level > verify.QUIET_DB]
    # every quiet inside the take, as (frames, the loud frame before, the loud frame after), longest first
    quiets = sorted(((b - a - 1, a, b) for a, b in zip(loud, loud[1:]) if b - a > 1), reverse=True)
    breaks, inside = quiets[:n - 1], quiets[n - 1:]
    shortest = breaks[-1][0] if breaks else math.inf
    unclear = inside and shortest < GAP_CLEAR * inside[0][0]
    uneven = breaks and breaks[0][0] > BREAK_ALIKE * shortest
    if not loud or len(breaks) < n - 1 or shortest * frame < WORD_GAP or unclear or uneven:
        raise wrong
    breaks.sort(key=lambda q: q[1])
    starts = [loud[0]] + [b for _, _, b in breaks]
    ends = [a + 1 for _, a, _ in breaks] + [loud[-1] + 1]
    middles = [0] + [(a + 1 + b) // 2 for _, a, b in breaks] + [len(db)]   # no word reaches past half a break
    reach, margin, out = round(SOFT_REACH / frame), round(MARGIN * verify.SR), []
    for start, end, low, high in zip(starts, ends, middles, middles[1:]):
        if (end - start) * frame < MIN_WORD:
            raise wrong
        first, last = start, end
        while first > low and start - first < reach and db[first - 1] > SOFT_DB:
            first -= 1
        while last < high and last - end < reach and db[last] > SOFT_DB:
            last += 1
        lo = max(first * verify.FRAME - margin, low * verify.FRAME)
        bound = high * verify.FRAME if high < len(db) else len(pcm) // 2   # the last word: the take's own end
        out.append(pcm[2 * lo: 2 * min(last * verify.FRAME + margin, bound)])   # 2 bytes a sample
    if max(map(len, out)) > PIECE_ALIKE * min(map(len, out)):
        raise wrong
    return out


def _fits(clip):
    """Whether a word ends before the next one's beat."""
    return len(clip) / 2 / verify.SR < draft.BEAT


def _recorded_words(voice, name):
    got = table(voice["cues"]) if voice.get("cues") else {}
    out = {}
    for word in WORDS:
        if word not in got:
            raise errors.CoachError(f'{name} has no recorded "{word}".')
        out[word] = audio.level(_pcm(got[word][0]))   # leveled when made, but a peaky one came out 2.5 dB low
        if not _fits(out[word]):
            raise errors.CoachError(f'{name}\'s recorded "{word}" runs {got[word][1]:.2f}s, past its one-second beat.')
    return out


def _spoken_words(say, name, hear):
    out = {}
    for ending, text in TAKES.items():
        said, why = ("three", "two", "one", ending), None
        for seed in SEEDS:
            try:
                pieces = split_spoken(say(text, seed), len(said))
            except errors.CoachError as e:
                why = str(e)
                continue
            fits = all(map(_fits, pieces))
            pieces = [audio.level(piece) for piece in pieces]
            if fits and (hear is None or verify.cut_heard(pieces, said, hear)):
                break
            why = "Its words weren't heard as cut." if fits else "A word ran past its one-second beat."
        else:
            raise errors.CoachError(f'{name} gave no "{text}" that could be used, in {len(SEEDS)} takes. The last one: '
                                    f"{why}")
        for word, piece in zip(said, pieces):
            out.setdefault(word, piece)   # three, two and one from the first line
    return {word: out[word] for word in WORDS}


def source_of(voice):
    """Where this voice's count and cue words come from (voices.COUNT_SOURCE): "recorded" or "spoken", which a voice
    with no cues/ always is."""
    return voices.COUNT_SOURCE.get(voice.get("engine"), "spoken") if voice.get("cues") else "spoken"


def words_pcm(voice, say, source=None, hear=None):
    """{word: PCM} for each of WORDS, each trimmed and under a beat: the coach's recorded clips, or cut from spoken
    takes, as source_of says; `source` overrides it. say(text, seed) is the engine's (engines.speaker), asked only for
    spoken words; one that raises errors.CoachError has another take tried. hear(pcm) -> words is the take
    checker's (engines.listener): with it, a spoken take's pieces must be heard as their words (verify.cut_heard), or
    another take is tried. Without it only the shape of the cut is checked (split_spoken), so a take cut in the wrong
    place can pass: two words run into one clip and another word split in two. Recorded words are never heard here:
    they were picked by ear. No cache: the caller keeps them. Raises errors.CoachError, naming the coach, when a word
    is missing or no take gives it under a beat."""
    name = voice.get("name", "This coach")
    recorded = (source or source_of(voice)) == "recorded"
    return _recorded_words(voice, name) if recorded else _spoken_words(say, name, hear)


def takes_of(voice):
    """The lines a block draft's count and cue words are cut from with this voice: none when they're recorded."""
    return list(TAKES.values()) if source_of(voice) == "spoken" else []


# The share of a block draft's speech a recording may have to say over: a paragraph that lost a sentence because the voice
# ran slower than its pace (mend.fit), a count taken again. Without it a slow voice stopped a recording nearly done.
AGAIN = 0.1


def block_speech(segments, voice):
    """Every text recording a block draft may have spoken: its lines, each extra included, the time checks, and one take
    of each count. The lint's price and the render's allowance both count these, so what was approved covers it all."""
    return ([text for seg in segments for line in blocks.lines(seg) for text, _ in draft.spans(line.text) if text]
            + blocks.time_checks(segments) + takes_of(voice))
