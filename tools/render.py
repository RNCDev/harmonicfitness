"""Render a segmented workout draft to one MP3, voicing each paragraph in-process.

Runs in the project's own environment, .venv (./harmonicfitness setup makes it; ./harmonicfitness
runs it there). Each local coach speaks with Phonon from its voice file, on the processor (tools/engines.py),
and its counts and cues are its recorded clips (tools/counts.py); a web
coach speaks by its saved voice on its own service (tools/cloud.py). A soft chime opens each segment after the first, a [chime]
marker rings it inside a segment, and a three-note tone marks the end of the
workout. A segment's spare seconds widen its paragraph breaks and then it ends
early, a slightly long segment is paid back from the next ones' spare time, the
whole workout is held within five percent of plan, and the result is
loudness-normalized for earbuds.

No app or server needed. Clips are cached in me/workouts/.audio-cache, so rerunning
after editing a few segments only re-renders what changed. Only one render runs at
a time: a second one waits for the first (two voice models don't fit in 16 GB).
Each MP3 gets a record of how it was made: <name>.build.json beside it, and a line
in me/workouts/.logs/builds.jsonl (where a web render that sent text and then stopped leaves a "failed" line).

./harmonicfitness build is the one way in: it lints the draft, holds it to its menu, and then calls run() (or
clips() and follow(), to render ahead) in its own process, and decides what a drift past the tolerance
means (exit 2).
"""
import datetime as dt
import json
import os
import re
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import errors  # noqa: E402
import blocks  # noqa: E402
import clipcache  # noqa: E402
import engines  # noqa: E402
import ffmpeg as ffmpeg_tool  # noqa: E402
import fileio  # noqa: E402
from locks import render_lock, stop_file  # noqa: E402
import draft  # noqa: E402
from draft import TOTAL_TOLERANCE, is_mark, parse, plan, spoken as is_spoken  # noqa: E402
import counts  # noqa: E402
from engines import SR  # noqa: E402
import mend  # noqa: E402
import paths  # noqa: E402
import verify  # noqa: E402
import wav  # noqa: E402
from voices import (EDGE, VOICE_USD_PER_SECOND, check_pace_file, clip_seconds, pace, record_beat, record_rate,  # noqa: E402
                    weight)
from audio import add_pulse, assemble, assemble_blocks, chime, end_tone, fit_or_stop, level  # noqa: E402
# tools/coachmaker still reaches these two through this module
from audio import SPEECH_LEVEL, speech_level  # noqa: E402,F401
from clipcache import cached, check_path, clip_cache, render_clip  # noqa: E402
from records import route as record_route, save_build_record, save_failed_record  # noqa: E402

BREAKER = 3           # web requests failing in a row ("unavailable") before a render stops sending
TARGET_LUFS = -16.0   # podcast level
# The limiter's ceiling, as a sample level: 0.75 (about -2.5 dBFS) lands the MP3's true peak near -1.5 dBTP, the
# headroom under 0 dBFS that loudnorm's TP=-1.5 gave, and holds the peaks a full gain to -16 LUFS would push over.
LIMIT = 0.75
MAX_GAIN_DB = 24.0   # a near-silent mix isn't raised past this: its hiss would be what the listener hears
# A gentle compressor ahead of the loudness pass, so quiet syllables stay audible over gym noise.
COMPRESS = "acompressor=threshold=-20dB:ratio=2.5:attack=15:release=250"
CHECK_TAKES = 4       # takes a local line gets (its seed, then the next ones) before the best one stands
FOLLOW_IDLE = 900    # seconds --follow waits with nothing new before it stops
FOLLOW_POLL = 2.0    # seconds between looks at the draft when nothing is new
CODECS = {".mp3": ["-c:a", "libmp3lame", "-b:a", "96k"],
          ".m4a": ["-c:a", "aac", "-b:a", "96k"],
          ".wav": ["-c:a", "pcm_s16le"]}


EBUR128_SUMMARY = re.compile(r"Summary:.*?Integrated loudness:\s*I:\s*(-?[\d.]+|-inf) LUFS\s*Threshold:\s*(-?[\d.]+|-inf) LUFS"
                             r".*?Loudness range:\s*LRA:\s*(-?[\d.]+) LU.*?True peak:\s*Peak:\s*(-?[\d.]+|-inf) dBFS", re.S)


def loudness_stats(stderr):
    """The loudness the encode's gain is worked out from, from the measuring pass's stderr: the summary ebur128
    prints (the probe encode() runs), or the JSON object loudnorm prints (an older probe). ebur128 gives no target
    offset, so it's 0."""
    e = EBUR128_SUMMARY.search(stderr or "")
    if e:
        i, thresh, lra, tp = e.groups()
        if "-inf" not in (i, thresh, tp):
            return {"input_i": i, "input_tp": tp, "input_lra": lra, "input_thresh": thresh, "target_offset": "0"}
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr or "")
    try:
        stats = json.loads(m.group(0)) if m else None
        if stats:
            for key in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset"):
                stats[key]
            return stats
    except (ValueError, KeyError):
        pass
    raise errors.RenderStopped(f"Couldn't read ffmpeg's loudness measurement ({ffmpeg_version() or 'ffmpeg'}). "
                     f"The end of its output was: {(stderr or '')[-300:].strip()}")


def ffmpeg_version():
    return ffmpeg_tool.version()


def gain_db(stats):
    """The gain that brings the measured mix to TARGET_LUFS, at most MAX_GAIN_DB either way."""
    return max(-MAX_GAIN_DB, min(MAX_GAIN_DB, TARGET_LUFS - float(stats["input_i"])))


def loudness_chain(stats):
    """The encode's filters: the compressor, the gain to the target, and a limiter for the peaks the gain pushes
    over. loudnorm did this in one filter but resamples to 192 kHz to do it: eight times slower (25 s against 3 s
    for thirty minutes on an Apple Silicon Mac, over six minutes on a throttled web worker), for the same level
    within 0.1 LU and the same peaks."""
    return f"{COMPRESS},volume={gain_db(stats):.2f}dB,alimiter=limit={LIMIT}:level=false"


def encode(pcm, out, title):
    """Two-pass loudness normalization (measured by ebur128, then a gain and a limiter), then encode by the
    output's extension (checked by preflight)."""
    ffmpeg = preflight(out)
    codec = CODECS[os.path.splitext(out)[1].lower()]
    timeout = max(120, 2 * len(pcm) / (2 * SR))   # 16-bit mono: a hung ffmpeg never holds the render lock forever
    with tempfile.TemporaryDirectory() as td:
        raw = os.path.join(td, "raw.wav")
        wav.write_wav(raw, pcm, SR)
        probe = _ffmpeg_run([ffmpeg, "-hide_banner", "-nostats", "-i", raw, "-af",
                             f"{COMPRESS},ebur128=peak=true", "-f", "null", "-"],
                            "measure the loudness", timeout)
        af = loudness_chain(loudness_stats(probe.stderr))
        # Encoded beside the output under a temporary name (its extension kept, so ffmpeg picks the format),
        # then renamed: an old MP3 is never left half-overwritten, and a failure leaves nothing behind.
        stem, ext = os.path.splitext(out)
        part = f"{stem}.part{ext}"
        try:
            _ffmpeg_run([ffmpeg, "-y", "-loglevel", "error", "-i", raw, "-af", af, "-ar", str(SR),
                         "-metadata", f"title={title}", *codec, part], "encode the audio", timeout)
            fileio.replace(part, out)   # on Windows, waits a moment for a player holding the old MP3
        finally:
            if os.path.exists(part):
                os.remove(part)


def _ffmpeg_run(cmd, what, timeout):
    """Run ffmpeg; a failure or a hang stops with the end of what it said, not a traceback."""
    return ffmpeg_tool.run(cmd, what, timeout)


def engine_version():
    try:
        with open(paths.VERSION_FILE, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return None


def _logged_name(voice):
    """The coach as a build records it, for log-session: its name, or a shadowed stock coach's folder name."""
    import personas
    where = voice.get("persona_dir") or (os.path.dirname(voice["voice_file"]) if voice.get("voice_file") else None)
    return personas.handle(voice["name"], where)


def build_record(draft_path, draft_sha256, out, voice, seed, clips_total, clips_rendered, planned, actual, drift,
                 render_seconds, started):
    """How an MP3 was made: enough to tell later what produced it. `draft_sha256` is the hash of the text
    that was rendered (the caller parsed it)."""
    show = paths.show
    return {"out": show(os.path.abspath(out)), "engine_version": engine_version(), "draft": show(os.path.abspath(draft_path)),
            "draft_sha256": draft_sha256, "voice": _logged_name(voice), "voice_key": voice["key"],
            "engine": voice["engine"], "model": voice["model"], "revision": voice["revision"],
            "backend": voice.get("backend"), "runtime": engines.runtime(voice),
            "ffmpeg": ffmpeg_version(), "seed": seed,
            "clips_total": clips_total, "clips_rendered": clips_rendered,
            "planned_s": round(planned, 2), "actual_s": round(actual, 2), "drift": round(drift, 4),
            "render_s": round(render_seconds, 1),
            "started_at": dt.datetime.fromtimestamp(started).astimezone().isoformat(timespec="seconds")}


def prepare_voice(voice, seed=42):
    """The voice as this render uses it, and cache_path(text), where a line's clip is cached. A damaged pace
    file stops the render now, not after it."""
    check_pace_file(voice.get("pace_file"))
    return voice, clip_cache(voice, seed)


def spoken_clips(segments, voice=None):
    """Every line the voice speaks, in order: the spoken spans, and each count or cue a coach without recorded
    counts says in words (counts.in_words)."""
    out = []
    for seg in segments:
        for para in plan(seg):
            for text, _ in para:
                if is_spoken(text):
                    out.append(text)
                elif is_mark(text) and counts.in_words(text, voice):
                    out.append(counts.in_words(text, voice))
    return out


def line_places(segments, voice=None):
    """{line: ["#7 Squats", ...]}: the segments each spoken line is in, numbered from 1 as the lint numbers them, so
    a take check that stops the build says where its line is (the site lets a fix touch only the segments named)."""
    out = {}
    for n, seg in enumerate(segments, 1):
        for text in dict.fromkeys(spoken_clips([seg], voice)):
            out.setdefault(text, []).append(f"#{n} {seg['label']}")
    return out


SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def _flat(text):
    return " ".join(verify.words(text))


def clip_cues(segments, voice=None):
    """{line: its coaching} for each spoken line that carries a story: the sentences of the line that aren't a
    story's, which hold the cue words a take must say (verify.cue_words). A story's numbers ("noon to one
    fifteen") and words like "left" or "last" are heard for clarity, never as cues, so they never force a retake or
    stop a build. A line with no story in it isn't listed: every cue word in it counts."""
    told = []
    for seg in segments:
        _, stories, _ = draft.story_split(seg)
        told += [f" {_flat(st)} " for st in stories if _flat(st)]
    if not told:
        return {}
    out = {}
    for text in dict.fromkeys(spoken_clips(segments, voice)):
        parts = [p for p in SENTENCE_RE.split(text) if p.strip()]
        coaching = [p for p in parts if not _flat(p) or not any(f" {_flat(p)} " in st for st in told)]
        if len(coaching) < len(parts):
            out[text] = " ".join(coaching)
    return out


def measure_beat(segments, voice, cache_path):
    """Record the seconds a piece of this build's counts said in words take (voices.record_beat), from their
    cached clips, so the next lint times them as this voice says them: every count of a coach without recorded counts,
    and a short count into a cue (counts.spoken_count) of one with them."""
    pieces, secs = 0, 0.0
    for seg in segments:
        for para in plan(seg):
            for text, _ in para:
                words = counts.in_words(text, voice) if is_mark(text) else None
                if words and cached(cache_path(words)):
                    pieces += len(draft.mark_pieces(text))
                    secs += os.path.getsize(cache_path(words)) / 2 / SR
    if pieces:
        record_beat(voice, pieces, secs)


def mark_audio(text, voice, clip):
    """A count's or cue's PCM: the coach's recorded clips on the beat, or the count in words from `clip`."""
    words = counts.in_words(text, voice)
    return clip(words) if words else counts.pcm(text, voice)


def _short(text, n=8):
    w = text.split()
    return " ".join(w[:n]) + ("..." if len(w) > n else "")


def empty_clip(text, path):
    """The error for a line whose clip holds no audio (or too little to be a take)."""
    return errors.RenderStopped(f"The clip for \"{_short(text)}\" came out empty ({path}): rerun to render it "
                                "again, or reword the line.")


class Ears:
    """The speech recognizer, loaded the first time it's needed and kept until `close`."""
    def __init__(self):
        self.hear = None

    def __call__(self, pcm):
        if self.hear is None:
            self.hear = engines.listener()
        return self.hear(pcm)

    def close(self):
        self.hear = None


class Hearing:
    """Hears each new local take on a worker thread while the engine renders the next, so the take check after
    the render has only its retakes left. The recognizer runs on the processor (ONNX), Phonon on its own
    threads; both release the interpreter while they work. A failure here (the recognizer won't load) is kept
    quiet: the take check then hears those clips itself, and says what went wrong."""
    def __init__(self, cache_path):
        import queue
        import threading
        self.cache_path, self.heard, self.error = cache_path, {}, None
        self.q = queue.Queue()
        self.thread = threading.Thread(target=self._run, name="hearing", daemon=True)
        self.thread.start()

    def add(self, text):
        self.q.put(text)

    def _run(self):
        hear = None
        while True:
            text = self.q.get()
            if text is None:
                break
            if self.error is not None:
                continue
            try:
                if hear is None:
                    hear = engines.listener()
                with open(self.cache_path(text), "rb") as f:
                    pcm = f.read()
                self.heard[text] = (pcm, hear(pcm))
            except BaseException as e:   # noqa: BLE001 - the take check hears it again and reports
                self.error = e

    def finish(self):
        """Wait for the clips queued so far; returns {text: (pcm heard, words heard)}."""
        self.q.put(None)
        self.thread.join()
        return self.heard


def check_one(voice, text, seed, cache_path, say, hear, rate, heard=None, cues=None):
    """Score one local clip against its line and render it again with the next seeds, up to CHECK_TAKES takes,
    while it fails; caches the best take and its verdict. `say` is a loaded voice or None (loaded on the first
    retake: returned for the next clip), `hear` an Ears, `heard` (pcm, words) when the clip was heard already.
    `cues`: the line's coaching (clip_cues), None for all of it. Returns (verdict, takes, say)."""
    with open(cache_path(text), "rb") as f:
        pcm = f.read()
    words = heard[1] if heard and heard[0] == pcm else hear(pcm)
    best, best_pcm, takes, say = best_take(voice, text, seed, pcm, words, say, hear, clip_seconds(text, voice, rate),
                                          cues)
    if best_pcm is not pcm:
        clipcache.write(cache_path(text), best_pcm)
    fileio.atomic_write(check_path(cache_path, text), json.dumps(best) + "\n")
    return best, takes, say


def best_take(voice, text, seed, pcm, words, say, hear, predicted, cues=None):
    """The take check on one line, with no cache: `pcm` its first take (spoken with `seed`), `words` what the
    recognizer heard in it, `predicted` its predicted seconds. While the best take fails, the line is spoken again
    with the next seeds, up to CHECK_TAKES takes; `say` is a loaded voice or None (loaded on the first retake),
    `hear` the recognizer. Returns (verdict, the best take's PCM, takes, say): the verdict as the cache keeps it,
    with its seed, takes and checker. `cues`: the line's coaching (clip_cues), None for all of it. check_one caches it
    here; the voice service (web/voiceservice/app.py) sends it."""
    best, best_seed, best_pcm = verify.judge(text, words, pcm, predicted, cues), seed, pcm
    takes = 1
    while not best["ok"] and takes < CHECK_TAKES:
        if say is None:
            say = engines.speaker(voice)
        take = say(text, seed + takes)
        v = verify.judge(text, hear(take), take, predicted, cues)
        if verify.rank(v) < verify.rank(best):
            best, best_seed, best_pcm = v, seed + takes, take
        takes += 1
    best.update(seed=best_seed, takes=takes, checker=verify.checker_id())
    return best, best_pcm, takes, say


def check_takes(voice, clips, seed, cache_path, say=None, heard=None, cues=None, places=None, excused=()):
    """Hear every local clip not checked yet with the speech recognizer and score it against its line
    (tools/verify.py). A take that misses a cue word, sounds broken or gets too many words wrong is
    rendered again with the next seeds, up to CHECK_TAKES takes, and the best one is cached under the
    line's own key, with its verdict beside it. Returns the summary for the build record; stops the
    build (exit 1) when a line's best take still misses a cue word, naming the line to reword. `say` is the
    voice the render just used, still loaded, so a retake doesn't load the model a second time; the caller
    releases it. `heard` holds the first takes a Hearing heard while the render ran ({text: (pcm, words)}):
    those aren't heard again, and the recognizer loads only when something is left to hear. `cues` is clip_cues:
    a story's words are never a cue. `places` is line_places, for naming a lost line's segment. A line in `excused` is
    heard like any other but never stops the build: a block draft's counts and time checks, whose words are the code's,
    so no writer can reword one."""
    cues = cues or {}
    lines = list(dict.fromkeys(clips))
    verdicts = {t: clipcache.verdict(check_path(cache_path, t)) for t in lines}
    todo = [t for t in lines if verdicts[t] is None]
    retried = 0
    heard = heard or {}
    if todo:
        started = time.time()
        hear = Ears()
        print(f"checking {len(todo)} take(s) by ear ({sum(t in heard for t in todo)} heard during the render)",
              flush=True)
        rate = pace(voice)[0]
        try:
            for n, text in enumerate(todo, 1):
                best, takes, say = check_one(voice, text, seed, cache_path, say, hear, rate, heard.get(text),
                                             cues.get(text))
                verdicts[text] = best
                if takes > 1:
                    retried += 1
                    kept = "the first that passed" if best["ok"] else "the best of them"
                    print(f"  [{n}/{len(todo)}] {takes} takes, kept {kept}: \"{_short(text)}\"", flush=True)
        finally:
            say = None   # the caller's own say (if it passed one) stays loaded until it lets go
            hear.close()
            engines.release()
        print(f"checked {len(todo)} take(s) in {(time.time() - started) / 60:.1f} min, {retried} rendered again",
              flush=True)
    return take_summary(verdicts, len(todo), retried, dict(cues, **dict.fromkeys(excused, "")), places)


def take_summary(verdicts, checked_now, retried, cues=None, places=None):
    """The take check's summary for the build record, from each line's verdict ({text: verdict}, every line of
    the build), saying which lines came out unclear; stops the build (exit 1) when a line's best take still
    misses a cue word, naming the line to reword and (`places`, line_places) each segment it's in. The local check
    and the voice service's share it. `cues` is
    clip_cues: a verdict cached before the coaching was told apart (or from an older voice service) is read again
    with a story's words left out, so a story's number never stops a build."""
    cues = cues or {}
    verdicts = {t: dict(v, missed_cues=verify.missed_cues(v["missed_cues"], cues[t])) if t in cues else v
                for t, v in verdicts.items()}
    lines = list(verdicts)
    missed = [(t, v) for t, v in verdicts.items() if v["missed_cues"]]
    unclear = [(t, v) for t, v in verdicts.items() if not v["ok"] and not v["missed_cues"]]
    for t, v in unclear:
        print(f"  Unclear after {v.get('takes', 1)} takes, kept the best: \"{_short(t)}\" heard as "
              f"\"{_short(v['heard'], 12)}\"{' (' + '; '.join(v['problems']) + ')' if v['problems'] else ''}",
              flush=True)
    summary = {"checked": True, "lines": len(lines), "checked_now": checked_now, "rendered_again": retried,
               "unclear": [t for t, _ in unclear], "missed_cues": [t for t, _ in missed]}
    if missed:
        lines = [f"{len(missed)} line(s) lost a cue word in every take ({CHECK_TAKES} each):"]
        for t, v in missed:
            lines.append(f"  \"{t}\"\n    heard: \"{v['heard']}\" (missing: {', '.join(v['missed_cues'])})")
            lines += [f"    {place}" for place in (places or {}).get(t, ())]
        # only what the lint takes: it refuses a cue alone between markers and a countdown written in words
        lines.append("Reword each one (the cue in a fuller sentence, or after one in the same paragraph; a countdown "
                     "stays its [count] marker) and rerun; the other clips are cached and checked.")
        raise errors.RenderStopped("\n".join(lines))
    return summary


def _nothing_sent(before):
    """How a stop before sending says so, once `before` characters of the same build have gone out already."""
    return f"nothing more was sent (after {before:,} characters)" if before else "nothing was sent"


def within_allowance(voice, chars, max_chars=None, before=0):
    """Stop before anything is sent when `chars` more would take this build past its allowance: its own `max_chars`
    (what was approved on the site), or on a web voice the profile's ceiling too, the lower of them. `before`
    characters of it have been sent already."""
    nothing = _nothing_sent(before)
    if voice.get("backend") == "remote":
        if max_chars and before + chars > max_chars:
            raise errors.RenderStopped(f"That's {before + chars:,} characters, over this build's allowance of "
                                       f"{max_chars:,} (--max-chars), so {nothing}. Shorten the script, or "
                                       "raise the allowance and rerun.")
        return
    import context
    ceiling = context.cloud_max_chars(context.profile()) if os.path.exists(paths.PROFILE) else context.CLOUD_MAX_CHARS
    if paths.SITE_VOICE and max_chars:   # the site: what the listener approved is the limit, as on its voice service
        ceiling = max(ceiling, max_chars + 1)
    if max_chars and max_chars < ceiling:
        if before + chars > max_chars:
            raise errors.RenderStopped(f"That's over this build's allowance of {max_chars:,} characters "
                                       f"(--max-chars), so {nothing}. Shorten the script, or raise the "
                                       "allowance and rerun.")
    elif before + chars > ceiling:
        raise errors.RenderStopped(f"That's over this profile's ceiling of {ceiling:,} characters a build "
                                   f"(cloud_max_chars in me/this-computer.toml), so {nothing}. Shorten the script, "
                                   "or raise the ceiling and rerun.")


def render_cloud(voice, todo, clips, seed, cache_path, sent, max_chars=None, before=0, order=None):
    """Send the clips not cached yet to the voice's service, a few at a time, after saying what it will cost
    and stopping if it's over the profile's ceiling (or the build's own `max_chars`, if lower), with the `before`
    characters this build has sent already. Each clip is cached as it lands, so a rerun after a failure sends only
    what's left. `order` is the session's paragraphs as they're heard, for the services that take a line's neighbors
    (`clips` when not given); a line that isn't in it is sent with none."""
    import cloud
    service = cloud.services()[voice["service"]]
    chars, usd = cloud.estimate(voice["service"], voice["model"], todo)
    print(f"Sending {chars:,} characters to {service['name']} ({voice['model']}): about ${usd:.2f} "
          f"(approximate; rates checked {service.get('rates_checked')})", flush=True)
    within_allowance(voice, chars, max_chars, before)
    long = [t for t in todo if voice.get("max_chars") and len(t) > voice["max_chars"]]
    if long:
        raise errors.RenderStopped(f"A paragraph runs {len(long[0])} characters, over {service['name']}'s "
                                   f"{voice['max_chars']} a request: split \"{' '.join(long[0].split()[:6])}...\" and "
                                   f"rerun; {_nothing_sent(before)}.")
    # each paragraph's real neighbors, for services that join them
    order = list(dict.fromkeys(clips if order is None else order))
    at = {t: i for i, t in enumerate(order)}
    started = time.time()
    audio_secs, measured_weight, done = 0.0, 0.0, 0
    failed, in_a_row = [], [0]   # requests that found the service unavailable; how many of those in a row
    from concurrent.futures import ThreadPoolExecutor, as_completed
    pool = ThreadPoolExecutor(max_workers=max(1, voice.get("concurrency") or 1))
    import threading
    stop = threading.Event()   # set by the first failure (or Ctrl-C), so no worker starts another request
    counting = threading.Lock()   # the workers add to sent["started"] together
    cloud.stop_on(stop)   # and no request already out retries once it's set
    try:
        say = engines.speaker(voice)   # the first request goes out here

        def one(text, **ctx):
            if stop.is_set():
                return None
            with counting:
                sent["started"] += len(text)   # counted as it goes out: a failure may still bill it
            try:
                secs = render_clip(say, text, seed, cache_path, **ctx)
            except cloud.ServiceError as e:
                if e.kind != "unavailable":
                    stop.set()
                    raise
                with counting:   # the service is struggling: the others still go, until BREAKER fail in a row
                    failed.append(e)
                    in_a_row[0] += 1
                    if in_a_row[0] >= BREAKER:
                        stop.set()
                return None
            except BaseException:
                stop.set()
                raise
            with counting:
                in_a_row[0] = 0
            return secs
        jobs = {}
        # the longest lines go out first, so the last requests still out are short ones: with a few at once,
        # the render no longer waits on one long line sent at the end
        for text in sorted(todo, key=len, reverse=True):
            i = at.get(text)
            ctx = {"previous_text": order[i - 1] if i else None,
                   "next_text": order[i + 1] if i is not None and i + 1 < len(order) else None}
            jobs[pool.submit(one, text, **ctx)] = text
        for job in as_completed(jobs):
            secs = job.result()
            if secs is None:
                continue
            done += 1
            audio_secs += secs
            measured_weight += weight(jobs[job])
            sent["chars"] += len(jobs[job])
            print(f"  [{done}/{len(todo)}] {secs:4.1f}s audio", flush=True)
        if failed:   # a clip is missing: the render stops here, with the first failure's reason
            first = failed[0]
            if in_a_row[0] >= BREAKER:
                raise cloud.ServiceError("unavailable", first.service, f"{first.message}; {BREAKER} requests in a "
                                         "row failed, so nothing more was sent", status=first.status)
            raise first
    except BaseException as e:   # anything at all: nothing still queued gets sent (and billed)
        stop.set()
        pool.shutdown(wait=True, cancel_futures=True)
        if done:
            record_rate(voice, measured_weight, audio_secs - EDGE * done)
        if isinstance(e, KeyboardInterrupt) and sent["started"]:
            # On the terminal, not only in the log: during a build the error descriptor points at the build log
            # (build.log_to), while sys.stdout still reaches the terminal (and the log as well).
            try:
                print(f"\nInterrupted: {sent['started']:,} characters sent to {service['name']}; {done} clips "
                      "cached; a rerun sends only the rest.", file=sys.stdout, flush=True)
            except (OSError, ValueError):
                pass
        if isinstance(e, cloud.ServiceError):
            if paths.WEB and e.kind != "bad_request":   # the site's own account, or its service, is what failed: not a
                # line to reword (RenderStopped), and nothing for the listener to change
                raise errors.VoiceServiceError(f"{e} The {done} clip(s) rendered are cached.") from e
            if e.listener_must_act:
                raise errors.RenderStopped(
                    f"{e}\nCheck the key with ./harmonicfitness keys (it's {service['key_var']} in me/.env), and the "
                    f"account's plan and balance at {service['name']}. The {done} clip(s) rendered are cached.",
                    exit_code=errors.SERVICE) from e
            advice = ("A rerun won't fix that by itself" if e.kind == "bad_request"
                      else "Rerun to send only the rest")
            raise errors.RenderStopped(f"{e}\n{advice}; the {done} clip(s) rendered are cached.") from e
        if isinstance(e, (OSError, ValueError)):   # a clip that couldn't be written or read: the listener's to fix
            raise errors.RenderStopped(f"Stopped sending to {service['name']}: {cloud.scrub(str(e))}. The {done} "
                                       "clip(s) rendered are cached.") from e
        raise   # a HarmonicFitnessError keeps its own message and code; anything else is a bug in the engine (exit 70)
    finally:
        cloud.stop_on(None)
    pool.shutdown()
    sent["usd"] += cloud.estimate(voice["service"], voice["model"], todo)[1]
    took = time.time() - started
    record_rate(voice, measured_weight, audio_secs - EDGE * len(todo), render_seconds=took)
    print(f"rendered {audio_secs / 60:.1f} min of speech in {took / 60:.1f} min", flush=True)


def _render_local(voice, todo, seed, cache_path, keep=False, on_clip=None):
    """Voice `todo` on the local engine, one clip at a time, and fold the measurements into the pace file. With
    `keep`, returns say() still loaded (the take check retakes with it; the caller releases it); otherwise, and
    always on a failure, the model is released here. `on_clip(text)` is called as each clip is cached (a
    Hearing, which hears it while the next renders)."""
    started = time.time()
    audio_secs, measured_weight, done, finished = 0.0, 0.0, 0, False
    say = None
    try:
        say = engines.speaker(voice)
        print(f"model ready in {time.time() - started:.0f}s", flush=True)
        speaking_started = time.time()
        for n, text in enumerate(todo, 1):
            t0 = time.time()
            secs = render_clip(say, text, seed, cache_path)
            if not cached(cache_path(text)):   # no audio: it would measure the voice as silent, and play as nothing
                raise empty_clip(text, cache_path(text))
            if on_clip is not None:
                on_clip(text)
            audio_secs += secs
            measured_weight += weight(text)
            done = n
            print(f"  [{n}/{len(todo)}] {secs:4.1f}s audio in {time.time() - t0:4.1f}s", flush=True)
        finished = True
    finally:
        if not (keep and finished):
            say = None
            engines.release()   # the model's memory isn't needed to assemble and encode, nor after a failure
        if not finished and done:   # what was rendered still measures the voice (not this computer's speed)
            record_rate(voice, measured_weight, audio_secs - EDGE * done)
    took = time.time() - speaking_started
    # The lint predicts this voice's length from its measured rate; the speed is this computer's.
    try:
        record_rate(voice, measured_weight, audio_secs - EDGE * len(todo), render_seconds=took)
    except BaseException:
        if say is not None:   # kept for the take check, which won't come now
            say = None
            engines.release()
        raise
    print(f"rendered {audio_secs / 60:.1f} min of speech in {took / 60:.1f} min "
          f"({took / audio_secs:.2f} times its length, not counting the model load)", flush=True)
    return say


def _render_remote(voice, todo, seed, cache_path, check=True, spent=None, max_chars=None, cues=None, before=0):
    """Voice `todo` on the voice service (tools/voiceclient.py), with the take check there when `check`, and fold
    the measurements into the pace file as the local render does. Within the build's own `max_chars` (the
    allowance approved on the site), the `before` characters it has sent already counted, or nothing is sent.
    `spent["busy_s"]` grows as each batch is answered, so a render that stops partway still says what machine time it
    took. Returns voiceclient.render's figures."""
    import voiceclient
    chars = sum(len(t) for t in todo)
    within_allowance(voice, chars, max_chars, before)
    print(f"sending {len(todo)} clip(s), {chars:,} characters, to the voice service", flush=True)
    got = voiceclient.render(voice, [(t, seed) for t in todo], cache_path, check=check, tally=spent, cues=cues)
    for text in todo:
        if not cached(cache_path(text)):
            raise empty_clip(text, cache_path(text))
    record_rate(voice, sum(weight(t) for t in todo), got["speech_s"] - EDGE * len(todo),
                render_seconds=got["busy_s"] or None)
    print(f"rendered {got['speech_s'] / 60:.1f} min of speech in {got['busy_s'] / 60:.1f} min on the voice service, "
          f"{got['retakes']} rendered again", flush=True)
    return got


def remote_check(clips, cache_path, checked_now, retried, cues=None, places=None, excused=()):
    """The take check's summary for a build the voice service checked: every line's verdict is in the cache by now
    (one that isn't means the service and this engine disagree, never a local re-hear: nothing hears here)."""
    verdicts = {t: clipcache.verdict(check_path(cache_path, t)) for t in dict.fromkeys(clips)}
    lost = [t for t, v in verdicts.items() if v is None]
    if lost:
        raise errors.VoiceServiceError(f"it left {len(lost)} line(s) without a take check this engine reads "
                                       f"(\"{_short(lost[0])}\"): deploy it at this engine's version and rerun.")
    return take_summary(verdicts, checked_now, retried, dict(cues or {}, **dict.fromkeys(excused, "")), places)


def preflight(out):
    """What must hold before a single clip is rendered (or billed), and again at the encode: the output's
    extension is one we encode, and ffmpeg is here to encode it. Returns ffmpeg's path."""
    if os.path.splitext(out)[1].lower() not in CODECS:
        raise errors.UsageError(f"The output must end in one of: {', '.join(CODECS)} (not {os.path.basename(out)})")
    ffmpeg = ffmpeg_tool.exe()
    if not ffmpeg:
        raise errors.RenderStopped(f"ffmpeg not found, and the environment's own copy isn't installed: rerun "
                         f"./harmonicfitness setup, or install it ({ffmpeg_tool.install_hint()})")
    return ffmpeg


def drift_message(drift, tolerance):
    return (f"The workout runs {'long' if drift > 0 else 'short'} by {abs(drift):.1%}, more than {tolerance:.0%}. "
            "The MP3 is made and delivered as it is; the coach's pace is now measured, so the next script lands closer.")


def run(segments, voice, out, draft_path, draft_sha256, seed=42, tolerance=TOTAL_TOLERANCE, no_chime=False,
        check=True, build_id=None, max_chars=None, bed=False, quiet=None):
    """_run, below; and when a build that spent something then made no MP3 (a request that failed, a lost cue, talk
    that doesn't fit, a failed encode), one "failed" line in builds.jsonl says what: the characters a web voice was
    sent, or the voice service's machine time."""
    started = time.time()
    spent = {"chars": 0, "started": 0, "usd": 0.0, "busy_s": 0.0, "recorded": False, "voice": voice}
    try:
        return _run(segments, voice, out, draft_path, draft_sha256, seed, tolerance, no_chime, check, build_id,
                    max_chars, bed, quiet, spent)
    except BaseException as e:
        if (spent["busy_s"] or spent["started"]) and not spent["recorded"]:
            save_failed_record(spent["voice"], out, draft_path, draft_sha256, spent, started, e, build_id)
        raise


class Voicing:
    """One build's clips, spoken as they're asked for: a block draft learns what it needs only from the clips it has.
    Every round goes through the same cache, route, take check, allowance (`max_chars`, over all of them) and cost
    (`spent`, run's), and is counted here for the build record. The caller holds the render lock."""

    def __init__(self, voice, seed, check, max_chars, spent):
        self.voice, self.cache_path = prepare_voice(voice, seed)
        spent["voice"] = self.voice
        self.seed, self.check, self.max_chars, self.spent = seed, check, max_chars, spent
        self.total = self.rendered = self.chars = 0   # clips asked for, clips spoken for this build, their characters
        self.checked = None                           # the take check's summary, every round together
        self.timings = {"render_s": 0.0, "check_s": 0.0}
        self.leveled = {}   # each line read and leveled once a build, however often it's said ("Rest.")

    def todo(self, clips, cache_path):
        """The clips still to speak. Counted under the lock, so clips a render that ran first cached aren't redone. On
        the voice service, a clip cached with no take check this engine reads is sent again: nothing here can hear it."""
        unheard = self.voice.get("backend") == "remote" and self.check
        return list(dict.fromkeys(t for t in clips if not cached(cache_path(t)) or (
            unheard and clipcache.verdict(check_path(cache_path, t)) is None)))

    def allow(self, clips):
        """Stop before the first round when all this build may have a service speak is over its allowance: a block draft
        asks for more once it has heard some, and a recording is never left half paid for."""
        if self.voice.get("backend") in ("cloud", "remote"):
            within_allowance(self.voice, sum(map(len, self.todo(clips, self.cache_path))), self.max_chars)

    def speak(self, clips, cues=None, places=None, seed=None, excused=(), order=None):
        """Have `clips` cached and checked: the ones not cached yet are spoken by the voice's route. `cues`, `places`
        and `excused` are check_takes', `order` is render_cloud's; `seed` asks for another take than the build's own."""
        voice, check = self.voice, self.check
        seed = self.seed if seed is None else seed
        cache_path = clip_cache(voice, seed)
        remote = voice.get("backend") == "remote"   # a stock local coach, spoken by the voice service
        todo = self.todo(clips, cache_path)
        print(f"{len(clips)} clips, {len(todo)} to render ({len(clips) - len(todo)} cached), "
              f"voice {voice['name']} on {voice['engine']}", flush=True)
        before, lap = self.chars, time.time()
        self.total += len(clips)
        self.rendered += len(todo)
        self.chars += sum(map(len, todo))
        if todo and voice.get("backend") == "cloud":
            render_cloud(voice, todo, clips, seed, cache_path, self.spent, max_chars=self.max_chars, before=before,
                         order=order)
        retakes = 0
        if todo and remote:
            retakes = _render_remote(voice, todo, seed, cache_path, check=check, spent=self.spent,
                                     max_chars=self.max_chars, cues=cues, before=before)["retakes"]
        say = None   # the local model, kept loaded from the render into the take check, then released once
        hearing, heard = None, {}
        try:
            if todo and voice.get("backend") not in ("cloud", "remote"):
                if check:   # hear each take while the next renders
                    hearing = Hearing(cache_path)
                try:
                    say = _render_local(voice, todo, seed, cache_path, keep=check,
                                        on_clip=hearing.add if hearing else None)
                finally:
                    if hearing is not None:
                        heard = hearing.finish()
            self.timings["render_s"], lap = self.timings["render_s"] + time.time() - lap, time.time()
            if voice.get("backend") == "cloud":
                checked = {"checked": False, "reason": "a web voice (each take is billed)"}
            elif not check:
                checked = {"checked": False, "reason": "--no-check"}
            elif remote:
                checked = remote_check(clips, cache_path, len(todo), retakes, cues, places, excused)
            else:
                checked = check_takes(voice, clips, seed, cache_path, say=say, heard=heard, cues=cues,
                                      places=places, excused=excused)
                heard = None
        finally:
            if say is not None:
                say = None
                engines.release()
        self.timings["check_s"] += time.time() - lap
        if self.checked and checked["checked"]:   # another round: its numbers and its lists join the ones before
            checked = {k: v if k == "checked" else self.checked[k] + v for k, v in checked.items()}
        self.checked = checked

    def seconds(self, text):
        """How long a line's clip runs, or None while it isn't cached."""
        path = self.cache_path(text)
        return os.path.getsize(path) / 2 / SR if cached(path) else None

    def read(self, text, seed=None):
        """A cached clip as it was spoken."""
        path = (self.cache_path if seed is None else clip_cache(self.voice, seed))(text)
        with open(path, "rb") as f:
            pcm = f.read()
        if len(pcm) < clipcache.MIN_BYTES:
            raise empty_clip(text, path)
        os.utime(path)   # marks the clip as recently used, for tools/cache.py prune
        return pcm

    def clip(self, text):
        """A cached clip, leveled for the mix."""
        if text not in self.leveled:
            self.leveled[text] = level(self.read(text))
        return self.leveled[text]


def _lay_segments(segments, voicing, limit, no_chime):
    """An ordinary draft on the plan's clock (audio.assemble): (pcm, the log's table, the fraction over or under plan,
    the record's own rows, the silences over `limit`)."""
    voice = voicing.voice
    segments = counts.inlined(segments, voice)   # a count said in words, in the breath of the line before it
    # each line's coaching, where it carries a story: a story's words are no cue
    voicing.speak(spoken_clips(segments, voice), clip_cues(segments, voice), line_places(segments, voice))
    measure_beat(segments, voice, voicing.cache_path)
    long_quiet, starts = [], []
    pcm, rows, drift = assemble(segments, voicing.clip, lead=b"" if no_chime else chime(), bell=chime(),
                                tail=b"" if no_chime else end_tone(),
                                mark=lambda text: mark_audio(text, voice, voicing.clip),
                                quiet=long_quiet, max_silence=limit, starts=starts)
    table = [f"{'#':>3} {'plan':>5} {'spoken':>6} {'fill':>5}  label"]
    table += [f"{i:>3} {planned:>5} {spoken:>6.1f} {spoken / planned:>5.0%}  {label}{flag}"
              for i, planned, spoken, label, flag in rows]
    return pcm, table, drift, {"timeline": starts}, long_quiet


def _count_words(voicing):
    """A block draft's count and cue words (counts.words_pcm), cut afresh each build from takes that are ordinary
    clips: cached, checked and paid for like any line. They're heard as cut where the take checker is installed;
    elsewhere (the site) only the shape of the cut is checked. When every take of one is refused the build stops, and
    those takes leave the cache: kept, they'd be refused again by every later build."""
    first, asked = counts.SEEDS[0], {}   # asked: {line: its takes' clips}
    ears = Ears() if voicing.check and engines.can_listen() else None

    def say(text, seed):
        seed += voicing.seed - first   # the build's own seed, then the next ones
        if seed != voicing.seed:       # the first takes were spoken with the lines
            voicing.speak([text], seed=seed, excused=[text], order=())
        cache_path = clip_cache(voicing.voice, seed)
        asked.setdefault(text, []).append(cache_path)
        verdict = clipcache.verdict(check_path(cache_path, text))
        if voicing.check and verdict and verdict["missed_cues"]:
            raise errors.CoachError(f"The take check didn't hear its \"{', '.join(verdict['missed_cues'])}\".")
        return voicing.read(text, seed)
    try:
        return counts.words_pcm(voicing.voice, say, hear=ears)
    except errors.CoachError as e:
        if not asked:   # a recorded word is at fault, which no new take mends
            raise
        text = list(asked)[-1]   # the line whose takes were all refused: words_pcm goes no further
        for cache_path in asked[text]:
            clipcache.forget(cache_path, text)
        raise errors.CoachError(f"{e} Build again: new takes are made of that line alone.") from e
    finally:
        if ears:
            ears.close()
            engines.release()


def _speak_blocks(segments, voicing, limit):
    """(where everything in a block draft goes, its count and cue words), every clip it needs spoken. Predicted lengths
    choose the first lines; the real ones may then want an extra, or leave room for a cue, so what is newly needed is
    spoken and the session is placed again. It ends: each round speaks a line that wasn't spoken, and there are only so
    many. Talk that runs over loses a sentence (mend.fit), and only a lone one too long for its block stops the build, before
    any extra is paid for."""
    voice, rate = voicing.voice, pace(voicing.voice)[0]
    takes = counts.takes_of(voice)
    voicing.allow(counts.block_speech(segments, voice))
    told, coaching = set(), set()
    for line in (line for seg in segments for line in blocks.lines(seg)):
        (told if line.role == "story" else coaching).update(text for text, _ in draft.spans(line.text) if text)
    cues = dict.fromkeys(told - coaching, "")   # a story's words are heard for clarity, never as a cue
    words, spoken = {}, set()

    def length(text):
        if text in words:
            return len(words[text]) / 2 / SR
        return voicing.seconds(text) or clip_seconds(text, voice, rate)

    while True:
        placed = blocks.place_all(segments, length, limit)
        if words:
            for n, gone in mend.fit(segments, placed, length, limit):   # in place: what the caller lays out too
                print(f"#{n}: taken out to fit its time: {gone}", flush=True)
            placed = blocks.place_all(segments, length, limit)
            fit_or_stop(segments, placed)
        places, times = {}, [item.text for one in placed for item in one.items if item.kind == "time"]
        for n, (seg, one) in enumerate(zip(segments, placed), 1):
            for text in dict.fromkeys(item.text for item in one.items if item.kind in ("line", "time")):
                places.setdefault(text, []).append(f"#{n} {seg['label']}")
        new = [text for text in places if text not in spoken]
        if words and not new:
            return placed, words
        order = [item.text for one in placed for item in one.items if item.kind == "line"]   # not the code's own words
        voicing.speak(new if words else new + takes, cues, places, excused=takes + times, order=order)
        spoken.update(new)
        words = words or _count_words(voicing)


def _lay_blocks(segments, voicing, limit, no_chime):
    """A block draft, each block exactly its planned length (audio.assemble_blocks): what _lay_segments returns."""
    placed, words = _speak_blocks(segments, voicing, limit)
    bell = chime()
    pcm, rows = assemble_blocks(segments, voicing.clip, words, limit, placed=placed,
                                bell=bytes(len(bell)) if no_chime else bell)
    long_quiet = [(q.first + 1, segments[q.first]["label"], round(q.seconds, 1), q.said)
                  for q in blocks.long_silences(segments, placed, limit)]
    table = [f"{'#':>3} {'at':>7} {'plan':>5} {'actual':>7}  label"]
    for row, one in zip(rows, placed):
        used = [f"{len(x)} {what}" for x, what in ((one.added, "extra(s) used"), (one.dropped, "cue(s) left out")) if x]
        table.append(f"{row['n']:>3} {row['at']:>7.1f} {row['planned']:>5} {row['actual']:>7.1f}  {row['label']}"
                     + (f"  ({', '.join(used)})" if used else ""))
    drift = len(pcm) / 2 / SR / sum(seg["seconds"] for seg in segments) - 1
    pcm += b"" if no_chime else end_tone()
    return pcm, table, drift, {
        "timeline": [{"at": round(row["at"], 1), "label": row["label"]} for row in rows], "blocks": rows}, long_quiet


def _run(segments, voice, out, draft_path, draft_sha256, seed, tolerance, no_chime, check, build_id, max_chars, bed,
         quiet, spent):
    """Render parsed `segments` with `voice` to `out` (.mp3, .m4a or .wav): the clips not cached yet (on the
    voice's service, or the local engine, under the render lock), the layout on the plan's clock (a block draft's by
    _lay_blocks), the pulse bed when `bed` (settings.toml), the loudness pass, the encode, and the build record. Each
    silence the laid-out audio holds over the limit (the lint checked predicted ones) goes into the `quiet` list, when
    given, and the record's `long_silences`. Returns the drift, the fraction the whole ran over (+) or under (-)
    plan; the caller decides what a drift past `tolerance` means (./harmonicfitness build exits 2). The caller has
    checked the draft against its menu: this renders what it's given."""
    preflight(out)
    started = time.time()
    voicing = Voicing(voice, seed, check, max_chars, spent)
    voice = voicing.voice
    lay = _lay_blocks if "kind" in segments[0] else _lay_segments   # draft.parse: a block draft's say their kind
    with render_lock(paths.CACHE):
        lap = time.time()
        pcm_all, table, drift, extra, long_quiet = lay(segments, voicing, draft.max_silence(bed), no_chime)
        voicing.leveled.clear()   # not held through the encode
        if bed:
            add_pulse(pcm_all)
        if quiet is not None:
            quiet += long_quiet
        timings = {k: round(secs, 1) for k, secs in voicing.timings.items()}   # seconds per stage, for the build record
        timings["assemble_s"] = round(time.time() - lap - sum(voicing.timings.values()), 1)

    print("\n" + "\n".join(table))

    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    lap = time.time()
    encode(pcm_all, out, os.path.splitext(os.path.basename(out))[0])
    timings["encode_s"] = round(time.time() - lap, 1)

    total = len(pcm_all) / 2 / SR
    planned_total = sum(seg["seconds"] for seg in segments)
    record = build_record(draft_path, draft_sha256, out, voice, seed, voicing.total, voicing.rendered, planned_total,
                          planned_total * (1 + drift), drift, time.time() - started, started)
    record["route"] = record_route(voice)
    if build_id:
        record["build_id"] = build_id
    record["check"] = voicing.checked
    record["timings"] = timings
    record.update(extra)
    record["bed"] = "pulse" if bed else "off"
    if long_quiet:
        record["long_silences"] = [{"segment": n, "label": label, "seconds": secs} for n, label, secs, _ in long_quiet]
    if voice.get("backend") == "cloud":
        record.update(chars_sent=spent["chars"], usd_estimate=round(spent["usd"], 4))
    if voice.get("backend") == "remote":   # the voice service's machine time, at its list price: an estimate, as a
        record.update(busy_s=round(spent["busy_s"], 1),   # web voice's is
                      usd_estimate=round(spent["busy_s"] * VOICE_USD_PER_SECOND, 6))
    save_build_record(record, out)
    spent["recorded"] = True   # its cost is in the MP3's record now
    print(f"\nWrote {out}: {total / 60:.1f} min audio, {drift:+.1%} of plan, "
          f"total time {(time.time() - started) / 60:.1f} min")
    return drift   # the caller says what a drift past its tolerance means (drift_message), and exits 2


def clips(voice, segments, seed=42):
    """--clips-only: render and cache the draft's clips once (local only), no timing check, no MP3."""
    voice, cache_path = prepare_voice(voice, seed)
    with render_lock(paths.CACHE):
        todo = list(dict.fromkeys(t for t in spoken_clips(segments, voice) if not cached(cache_path(t))))
        if todo:
            _render_local(voice, todo, seed, cache_path)
    print(f"Clips cached for {len(segments)} segment(s); the full build reuses them.")


FOLLOW_CHECK_GB = 12   # memory a computer needs to keep the recognizer loaded beside Phonon while a draft is written


def follow_checks(check=True):
    """Whether render-ahead also checks each take as it lands: asked for (not --no-check), with the memory to
    keep both models loaded while the writer works."""
    if not check:
        return False
    import machine
    try:
        return float(machine.facts().get("mem_gb") or 0) >= FOLLOW_CHECK_GB
    except ValueError:
        return False


def follow(voice, draft_path, seed=42, idle=FOLLOW_IDLE, check=True):
    """Render ahead of a draft that's still being written (local only). Rereads the draft between clips, so
    each new or edited paragraph renders as it appears, one at a time with the model kept
    loaded; a draft caught mid-edit is read again a moment later. With `check` (and the memory for it,
    follow_checks), each take is heard and checked as it lands, retakes included, so the full build finds
    it checked. Stops when another render asks for the lock (the full build, which then renders what's left),
    or after `idle` seconds with nothing new."""
    check = follow_checks(check)
    voice, cache_path = prepare_voice(voice, seed)
    stop = stop_file(paths.CACHE)
    with render_lock(paths.CACHE, follow=True):
        if os.path.exists(stop):   # left by a render-ahead that ended before it saw it
            os.remove(stop)
        print(f"Rendering ahead of {draft_path} with {voice['name']}; stops when the build starts "
              f"or after {idle:.0f}s with nothing new.", flush=True)
        say, done, audio_secs, measured_weight = None, 0, 0.0, 0.0
        hear, rate, checked = Ears(), None, 0
        ahead_cues = {}
        idle_since = time.time()
        while not os.path.exists(stop):
            try:
                with open(draft_path, encoding="utf-8") as f:
                    segs = parse(f.read())
                    todo = [t for t in spoken_clips(segs, voice) if not cached(cache_path(t))]
                    ahead_cues = clip_cues(segs, voice) if todo else {}
            except (OSError, ValueError, *errors.PROBLEMS):   # missing for now, or caught mid-edit
                todo = []
            if not todo:
                if time.time() - idle_since > idle:
                    print(f"Nothing new for {idle:.0f}s; stopping.", flush=True)
                    break
                time.sleep(FOLLOW_POLL)
                continue
            if say is None:
                say = engines.speaker(voice)
            t0 = time.time()
            secs = render_clip(say, todo[0], seed, cache_path)
            done, audio_secs, measured_weight = done + 1, audio_secs + secs, measured_weight + weight(todo[0])
            print(f"  [{done}] {secs:4.1f}s audio in {time.time() - t0:4.1f}s", flush=True)
            if check and clipcache.verdict(check_path(cache_path, todo[0])) is None:
                rate = rate or pace(voice)[0]
                try:
                    best, takes, say = check_one(voice, todo[0], seed, cache_path, say, hear, rate,
                                                 cues=ahead_cues.get(todo[0]))
                    checked += 1
                    if not best["ok"]:
                        print(f"  unclear after {takes} takes: \"{_short(todo[0])}\" (the build reports it)", flush=True)
                except (errors.EngineError, OSError) as e:   # the checker won't load: the build checks instead
                    print(f"  not checking ahead ({e}); the build checks these clips", flush=True)
                    check = False
            idle_since = time.time()
        if os.path.exists(stop):
            os.remove(stop)
        hear.close()
        if say is not None:
            del say
            engines.release()
        if done:
            record_rate(voice, measured_weight, audio_secs - EDGE * done)
    print(f"Rendered {done} clip(s) ahead" + (f", {checked} checked" if checked else "")
          + "; the full build reuses them.", flush=True)
