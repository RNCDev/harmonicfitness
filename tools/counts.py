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
"""
import functools
import os
import re
import tomllib
import wave

import draft
import errors
import paths

FILE = "cues.toml"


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
    """`segments` as the site's Qwen voice speaks them (paths.SITE_QWEN): a count said in words goes in one request with
    the words before it in its line, since a request starts its intonation from nothing and "Three, two, one, go." sent
    alone sounded like another recording (by ear, 2026-12-26). What follows the count stays its own clip, as written.
    The draft and the lint keep the marker; any other voice's segments come back as they are."""
    if not (paths.SITE_QWEN and voice and voice.get("backend") == "cloud"):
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
