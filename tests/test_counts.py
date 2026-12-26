"""Counts and cues: [count N cue] and [cue x] in a draft play a coach's recorded clips on a one-second beat."""
import math
import os
import re
import struct
import sys
import tempfile
import unittest
import wave
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import audio  # noqa: E402
import counts  # noqa: E402
import draft  # noqa: E402
import errors  # noqa: E402
import tts_build  # noqa: E402
import voices  # noqa: E402
from draft import parse, spans, spoken  # noqa: E402
from render import SR  # noqa: E402

NUMBER = 0.5      # every number clip in the fixture, in seconds
CUE = 0.6         # every cue clip but switch sides
SIDES = 0.9


def write_wav(path, seconds, value):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(struct.pack("<h", value) * int(round(seconds * SR)))


def make_cues(folder):
    """A coach's cues/ folder as tools/coachmaker/cues.py keep writes it, with silent-ish clips: each number's
    samples hold its value (one is 1, ten is 10), so a test can tell where each landed."""
    os.makedirs(folder, exist_ok=True)
    lines = []
    for n, word in enumerate(draft.NUMBER_WORDS, 1):
        write_wav(os.path.join(folder, word + ".wav"), NUMBER, n)
        lines += [f"[count.{word}]", f'words = "{word.title()}."', "seed = 42", f"seconds = {NUMBER}", ""]
    for i, cue in enumerate(draft.CUE_NAMES):
        file = cue.replace(" ", "-") + ".wav"
        secs = SIDES if cue == "switch sides" else CUE
        write_wav(os.path.join(folder, file), secs, 100 + i)
        lines += [f"[cue.{cue.replace(' ', '_')}]", f'file = "{file}"', f'words = "{cue.capitalize()}."', "seed = 42",
                  f"seconds = {secs}", ""]
    with open(os.path.join(folder, counts.FILE), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return folder


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cues = make_cues(os.path.join(self.tmp.name, "cues"))
        self.voice = {"engine": "phonon", "key": "x", "name": "Coach Test", "cues": self.cues}
        self.pace = mock.patch("voices.pace", return_value=(10.0, True))
        self.pace.start()

    def tearDown(self):
        self.pace.stop()
        self.tmp.cleanup()

    def issues(self, text, voice="default"):
        report = tts_build.lint(parse("@@ 30 | A\n" + text + "\n"), voice=self.voice if voice == "default" else voice)
        row = report.rows[0]
        return row.clip_issues + row.line_issues


class Lint(Base):
    def test_markers_are_their_own_spans_and_no_words(self):
        got = spans("Pick up the dumbbells. [count 5 go] Drive the floor away.")
        self.assertEqual(got, [("Pick up the dumbbells.", 0.0), ("[count 5 go]", 0.0), ("Drive the floor away.", 0.0)])
        self.assertFalse(spoken("[count 5 go]"))
        self.assertFalse(spoken("[cue rest]"))
        self.assertEqual(spans("[cue  Switch   Sides] [pause 2s]"), [("[cue switch sides]", 2.0)])
        self.assertEqual(draft.count_of("[count 5 go]"), (5, "go"))
        self.assertEqual(draft.count_of("[count 3]"), (3, None))
        self.assertEqual(draft.count_of("[count 4 switch sides]"), (4, "switch sides"))
        self.assertEqual(draft.cue_of("[cue hold]"), "hold")
        self.assertIsNone(draft.count_of("[count five]"))
        self.assertEqual(tts_build.lint_line(1, "Ready. [count 5 go] And [cue rest]"), [])
        self.assertEqual(tts_build.word_count([(1, "Ready now. [count 5 go] [cue rest]")]), 2)
        seg = parse("@@ 30 | A\nGood set.\n[story]\nThe Flyers won last night.\n[/story]\nBack to it.\n")[0]
        self.assertEqual(draft.plan(seg), [[("Good set. The Flyers won last night. Back to it.", 0.0)]])

    def test_what_the_lint_says_of_counts_and_cues(self):
        """Each row: the text after a line of coaching, the coach (recorded counts or none), and whether the lint
        refuses it (and with what words)."""
        words = dict(self.voice, cues=None)
        rows = (
            ("Pick up the dumbbells. [count 5 go] Drive the floor away.", self.voice, None),
            *((t, self.voice, "") for t in ("[count 1]", "[count 11]", "[count five]", "[count 3 jump]",
                                            "[cue jump]", "[cue]")),
            *((t, self.voice, "[count") for t in ("Three, two, one, rest.", "Five. Four. Three. Two. One. Go!",
                                                  "ten nine eight, and go")),
            ("Two, one, and rest now.", self.voice, None),
            ("Three, two, one, rest.", words, None),          # a coach without recorded counts says them
            ("[count 3 go]", words, None),
            ("[story] The launch went on time: ten, nine, eight, and liftoff. [/story]", self.voice, None),
            ("[story] The Flyers won last night. [/story] Back to it.", self.voice, None),
            ("[pause 1s] Rest.", self.voice, "[cue rest]"),   # the one-word rule points to cue markers
        )
        for text, voice, refused in rows:
            with self.subTest(text=text):
                got = self.issues("Keep the elbows soft. " + text, voice)
                if refused is None:
                    self.assertEqual(got, [])
                else:
                    self.assertEqual(len(got), 1, got)
                    self.assertIn(refused, got[0])


    def test_a_short_count_into_a_cue_is_spoken_and_heard_by_the_take_check(self):
        """A short count into a cue is a spoken line for every coach, so the render voices it and the take check hears
        it; a longer countdown, a count with no cue and a cue alone stay the recorded clips, on the beat."""
        import render
        self.assertEqual(counts.in_words("[count 3 go]", self.voice), "Three, two, one, go.")
        self.assertEqual(counts.in_words("[count 2 switch sides]", self.voice), "Two, one, switch sides.")
        for recorded in ("[count 5 go]", "[count 3]", "[cue rest]"):
            with self.subTest(recorded=recorded):
                self.assertIsNone(counts.in_words(recorded, self.voice))
        segs = parse("@@ 30 | A\nKeep the elbows soft. [count 3 go] Drive up. [count 5 rest]\n")
        self.assertIn("Three, two, one, go.", render.spoken_clips(segs, self.voice))
        self.assertNotIn("Five, four, three, two, one, rest.", render.spoken_clips(segs, self.voice))


def tone(seconds, amplitude=8000):
    return struct.pack(f"<{round(seconds * SR)}h", *(int(amplitude * math.sin(2 * math.pi * 300 * i / SR))
                                                    for i in range(round(seconds * SR))))


def quiet(seconds):
    return bytes(2 * round(seconds * SR))


def take(*words, gap=0.08):
    """A spoken take: the words (PCM each) with `gap` seconds of quiet between them."""
    return quiet(0.1) + quiet(gap).join(words) + quiet(0.1)


def secs(pcm):
    return len(pcm) / 2 / SR


class SplitSpoken(unittest.TestCase):
    def test_words_apart_are_cut_apart(self):
        got = counts.split_spoken(take(*[tone(0.3)] * 4), 4)
        self.assertEqual(len(got), 4)
        for piece in got:
            self.assertTrue(0.3 <= secs(piece) <= 0.4, secs(piece))

    def test_words_run_together_are_refused(self):
        with self.assertRaises(errors.CoachError):
            counts.split_spoken(take(tone(1.2)), 4)
        with self.assertRaises(errors.CoachError):   # a word short: never a cut inside a word to make up the number
            counts.split_spoken(take(tone(0.3), tone(0.3) + quiet(0.06) + tone(0.2), tone(0.3), gap=0.4), 4)

    def test_a_long_stop_never_stands_in_for_two_words_run_together(self):
        """"three two" said as one and a stop in "switch" long enough to be a break: four pieces, one of them wrong."""
        for stop, gap, tail in ((0.1, 0.4, 0.2), (0.12, 0.4, 0.2), (0.12, 0.2, 0.2), (0.1, 0.4, 0.3)):
            with self.subTest(stop=stop, gap=gap, tail=tail), self.assertRaises(errors.CoachError):
                counts.split_spoken(take(tone(0.7), tone(0.3), tone(0.3) + quiet(stop) + tone(tail), gap=gap), 4)

    def test_a_stop_inside_a_word_is_no_word_break(self):
        switch = tone(0.3) + quiet(0.06) + tone(0.2)
        got = counts.split_spoken(take(tone(0.3), tone(0.3), tone(0.3), switch, gap=0.4), 4)
        self.assertGreaterEqual(secs(got[3]), 0.56)

    def test_a_soft_start_and_ending_are_kept(self):
        soft = tone(0.06, 120)   # about -52 dBFS: under the silence line, part of the word
        got = counts.split_spoken(take(soft + tone(0.3) + soft, tone(0.3), gap=0.4), 2)
        self.assertGreaterEqual(secs(got[0]), 0.42)

    def test_the_last_word_runs_to_the_takes_own_end(self):
        pcm = tone(0.3) + quiet(0.4) + tone(0.31)   # ends partway through a 20 ms frame, with no quiet after
        self.assertEqual(len(counts.split_spoken(pcm, 2)[1]), len(tone(0.31)) + len(quiet(counts.MARGIN)))

    def test_a_click_is_no_word(self):
        with self.assertRaises(errors.CoachError):
            counts.split_spoken(take(tone(0.3), tone(0.04), gap=0.4), 2)


WORDS = ["three", "two", "one", "go", "rest", "switch"]


class WordsPcm(Base):
    def spoken(self, bad_takes=0):
        """A stand-in engine: each word a tone at its own level; the first `bad_takes` takes of a line run together."""
        asked = []

        def say(text, seed):
            asked.append((text, seed))
            if sum(t == text for t, _ in asked) <= bad_takes:
                return take(tone(1.5))
            long = 0.1 if text.endswith("rest,") else 0
            return take(*[tone(0.3 + long, a) for a in (8000, 2000, 8000, 4000)], gap=0.3)
        return say, asked

    def never(self, text, seed):
        self.fail("recorded counts are never spoken")

    def test_recorded_words_are_the_coachs_own_clips_equally_loud(self):
        for i, word in enumerate(WORDS):
            with wave.open(os.path.join(self.cues, word + ".wav"), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SR)
                w.writeframes(tone(0.3 + i / 100, 2000 + 1500 * i))
        got = counts.words_pcm(self.voice, self.never, source="recorded")
        self.assertEqual(list(got), WORDS)
        self.assertEqual([round(secs(pcm), 2) for pcm in got.values()], [0.3, 0.31, 0.32, 0.33, 0.34, 0.35])
        levels = [audio.speech_level(pcm) for pcm in got.values()]
        self.assertLess(max(levels) - min(levels), 1.0)

    def test_a_missing_or_long_word_stops_and_names_the_coach(self):
        for name, fault in (("go", os.remove), ("rest", lambda p: write_wav(p, 1.0, 5))):
            with self.subTest(word=name):
                folder = make_cues(os.path.join(self.tmp.name, name, "cues"))
                fault(os.path.join(folder, name + ".wav"))
                with self.assertRaises(errors.CoachError) as e:
                    counts.words_pcm(dict(self.voice, cues=folder), self.never, source="recorded")
                self.assertIn("Coach Test", str(e.exception))
                self.assertIn(name, str(e.exception))

    def test_spoken_words_come_from_their_endings_takes_and_sound_equally_loud(self):
        say, asked = self.spoken()
        got = counts.words_pcm(self.voice, say, source="spoken")
        self.assertEqual(list(got), WORDS)
        self.assertEqual([t for t, _ in asked],
                         ["Three, two, one, go.", "Three, two, one, rest,", "Three, two, one, switch."])
        self.assertGreater(secs(got["rest"]), secs(got["go"]))   # the last word of its own take
        levels = [audio.speech_level(pcm) for pcm in got.values()]
        self.assertLess(max(levels) - min(levels), 1.0)

    def test_a_take_that_wont_split_is_spoken_again_then_refused(self):
        say, asked = self.spoken(bad_takes=1)
        counts.words_pcm(self.voice, say, source="spoken")
        self.assertEqual(len(asked), 6)
        self.assertNotEqual(asked[0][1], asked[1][1])   # another seed, never the same take again
        say, asked = self.spoken(bad_takes=99)
        with self.assertRaises(errors.CoachError) as e:
            counts.words_pcm(self.voice, say, source="spoken")
        self.assertIn("Coach Test", str(e.exception))
        self.assertEqual(len(asked), len(counts.SEEDS))

    def test_the_setting_picks_the_source_and_a_voice_without_recorded_counts_speaks_them(self):
        for setting, cues, spoken_ in (("recorded", self.cues, False), ("recorded", None, True),
                                       ("spoken", self.cues, True)):
            with self.subTest(setting=setting, cues=bool(cues)), mock.patch.dict(voices.COUNT_SOURCE, phonon=setting):
                say, asked = self.spoken()
                counts.words_pcm(dict(self.voice, cues=cues), say)
                self.assertEqual(bool(asked), spoken_)


PITCH = {"three": 200, "two": 300, "one": 400, "go": 500, "rest": 600, "switch": 700}


def voiced(word, seconds=0.3):
    """A stand-in for `word` said: a tone at the word's own pitch, so a stand-in recognizer can tell which it hears."""
    return struct.pack(f"<{round(seconds * SR)}h", *(int(8000 * math.sin(2 * math.pi * PITCH[word] * i / SR))
                                                    for i in range(round(seconds * SR))))


def hear_tones(pcm):
    """The stand-in recognizer: the words whose pitches sound in `pcm`, in order, one for each unbroken stretch of a
    pitch. A stretch under 0.25 s is a fragment, heard as nothing."""
    heard, step = [], SR // 20
    for chunk in re.split(rb"(?:\x00\x00){240,}", pcm):
        samples = struct.unpack(f"<{len(chunk) // 2}h", chunk[: len(chunk) // 2 * 2])
        if len(samples) < SR // 4:
            continue
        last = None
        for i in range(0, len(samples) - step + 1, step):
            part = samples[i:i + step]
            hz = sum(a < 0 <= b for a, b in zip(part, part[1:])) * SR / step
            word = min(PITCH, key=lambda w: abs(PITCH[w] - hz))
            if word != last:
                heard.append(word)
            last = word
    return " ".join(heard)


class HeardCut(Base):
    """A spoken take cut evenly but wrongly, "three two" run together and "switch" cut at its stop: only hearing each
    piece catches it."""

    def say(self, wrong_takes):
        asked = []

        def say(text, seed):
            asked.append(text)
            end = text.rstrip(".,").split()[-1]
            if end == "switch" and asked.count(text) <= wrong_takes:
                return take(voiced("three", 0.4) + voiced("two"), voiced("one"),
                            voiced("switch") + quiet(0.1) + voiced("switch"), gap=0.16)
            return take(*[voiced(w) for w in ("three", "two", "one", end)], gap=0.3)
        return say, asked

    def test_the_ratios_alone_accept_the_wrong_cut(self):
        say, _ = self.say(wrong_takes=1)
        self.assertEqual(len(counts.split_spoken(say("Three, two, one, switch.", 42), 4)), 4)

    def test_a_wrong_cut_is_refused_and_a_right_take_passes(self):
        say, asked = self.say(wrong_takes=1)
        got = counts.words_pcm(self.voice, say, source="spoken", hear=hear_tones)
        self.assertEqual(len(asked), 4)   # the switch line said again
        self.assertEqual({word: hear_tones(pcm) for word, pcm in got.items()}, {word: word for word in WORDS})

    def test_the_coach_is_named_when_no_take_is_heard_right(self):
        say, asked = self.say(wrong_takes=99)
        with self.assertRaises(errors.CoachError) as e:
            counts.words_pcm(self.voice, say, source="spoken", hear=hear_tones)
        self.assertIn("Coach Test", str(e.exception))
        self.assertEqual(asked.count("Three, two, one, switch."), len(counts.SEEDS))

    def test_the_last_reason_a_take_was_refused_is_the_one_given(self):
        def lost(text, seed):
            raise errors.CoachError(f"no go in take {seed}")
        with self.assertRaisesRegex(errors.CoachError, f"no go in take {counts.SEEDS[-1]}"):
            counts.words_pcm(self.voice, lost, source="spoken")
        with self.assertRaisesRegex(errors.CoachError, "separate words"):
            counts.words_pcm(self.voice, lambda text, seed: take(tone(1.5)), source="spoken")
        with self.assertRaisesRegex(errors.CoachError, "heard"):
            counts.words_pcm(self.voice, self.say(wrong_takes=99)[0], source="spoken", hear=hear_tones)


class CoachMaker(unittest.TestCase):
    """The maintainer's count and sample tools (tools/coachmaker/): a number's take is never passed on the number
    before it, and a sample is kept only with the very counts and cues it was made with."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools",
                                        "coachmaker"))

    def test_a_number_never_passes_on_its_left_neighbour(self):
        import cues
        for w in cues.NUMBERS:
            with self.subTest(number=w):
                before = cues.NUMBERS.index(w) - 1
                self.assertNotIn(cues.NUMBERS[before] if before >= 0 else None, cues.context_words(w))
                self.assertEqual(cues.context_words(w)[0], w)
        self.assertEqual(cues.context_words("one"), ["one", "go"])
        self.assertEqual(cues.number_heard("nine", "Nine.", ""), "alone")
        self.assertEqual(cues.number_heard("nine", "Nein", "Nine, eight."), "in context")
        self.assertIsNone(cues.number_heard("nine", "Nein", "Ten, nine."))      # its left neighbour: never
        self.assertIsNone(cues.number_heard("nine", "", "Nine, eight."))         # a silent take: never
        self.assertIsNone(cues.number_heard("nine", "Nein", "Nine."))
        self.assertEqual(cues.number_heard("one", "Won", "One, go."), "in context")

    def test_a_sample_is_kept_only_with_its_own_counts(self):
        import sample
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        coach = os.path.join(tmp.name, "coach-test-local")
        made_with = make_cues(os.path.join(tmp.name, "stage", "cues"))
        out = os.path.join(tmp.name, "samples")
        os.makedirs(os.path.join(out, "test"))
        mp3 = os.path.join(out, "test-sample.mp3")
        with open(mp3, "wb") as f:
            f.write(b"ID3 sample")
        import json
        with open(os.path.join(out, "test", "summary.json"), "w", encoding="utf-8") as f:
            json.dump({"mp3": mp3, "cues": made_with, "cue_hashes": sample.cue_hashes(made_with),
                       "pace": {"key": "k|phonon|m", "weight": 400.0, "seconds": 31.0}}, f)
        make_cues(os.path.join(coach, "cues"))   # the same words, seeds and lengths, from other takes
        with open(os.path.join(coach, "cues", "five.wav"), "r+b") as f:
            f.seek(-2, os.SEEK_END)
            f.write(struct.pack("<h", 7))
        with mock.patch.object(sample.common, "folder", return_value=coach), \
                mock.patch.object(sample, "pace_key", return_value="k|phonon|m"):
            with self.assertRaises(SystemExit) as e:
                sample.keep(out, "test", "Coach Test")
            self.assertIn("other counts and cues", str(e.exception.code))
            for name in ("sample.mp3", "pace.json"):
                self.assertFalse(os.path.exists(os.path.join(coach, name)), name)
            with self.assertRaises(SystemExit) as e:   # never made: a plain refusal
                sample.keep(os.path.join(tmp.name, "nowhere"), "test", "Coach Test")
            self.assertIn("no sample made", str(e.exception.code))
            make_cues(os.path.join(coach, "cues"))   # now byte for byte what the sample was made with
            sample.keep(out, "test", "Coach Test")
            with open(os.path.join(coach, "pace.json"), encoding="utf-8") as f:
                self.assertTrue(json.load(f)["k|phonon|m"]["shipped"])


if __name__ == "__main__":
    unittest.main()
