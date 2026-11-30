"""Where a workout's files live in the context folder: one folder per workout.

    me/workouts/
      2026-10-25-strength-25/      one workout: <stem>.draft.txt, .brief.md, .menu.json, then the build's
                                   <name>.txt and <name>.build.json (and <name>.mp3 until it's delivered, or
                                   while it's among the newest keep_mp3)
      checks/                      smoke tests and any build whose draft isn't in a workout folder
      research/                    told.jsonl, reserve/, videos/, puzzles/, and daily/ (each day's sheet and feeds)
      .audio-cache/, .logs/        rendered clips and build logs
"""
import datetime
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import errors  # noqa: E402
import fileio  # noqa: E402
import paths  # noqa: E402

NOT_WORKOUTS = ("checks", "research", "drafts")
# The build record's reason when the web client keeps the MP3 to upload it (build.delivery_plan): one made on the site
WEB_CLIENT_KEPT = "the web client uploads the MP3"


def session_dir(stem, workouts=None):
    """The folder for the workout whose draft has this stem (a path or a bare stem)."""
    return os.path.join(workouts or paths.WORKOUTS, os.path.basename(stem))


def out_dir(draft, workouts=None):
    """Where a build of `draft` writes: the draft's own workout folder, else checks/."""
    workouts = os.path.abspath(workouts or paths.WORKOUTS)
    parent = os.path.dirname(os.path.abspath(draft))
    name = os.path.basename(parent)
    if os.path.dirname(parent) == workouts and name not in NOT_WORKOUTS and not name.startswith("."):
        return parent
    return os.path.join(workouts, "checks")


# What a file name may not hold on Windows (and so nowhere: drafts and folders move between a Mac and a PC). A
# colon there writes the text into a hidden side stream ("Workout 1: Strength") or leaves the folder ("D:foo").
UNSAFE_NAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED_NAMES = {"con", "prn", "aux", "nul", *(f"com{n}" for n in range(1, 10)), *(f"lpt{n}" for n in range(1, 10))}


def safe_name(name):
    """`name` when it can be a file name on every computer, else errors.UsageError (exit 64) saying why: no
    < > : " / \\ | ? * or control character, no trailing dot or space, not "." or "..", and not a name Windows
    keeps for a device (con, prn, aux, nul, com1-9, lpt1-9, with any extension)."""
    bad = sorted(set(UNSAFE_NAME_RE.findall(name)))
    if bad:
        shown = " ".join(repr(c) if ord(c) < 32 else c for c in bad)
        raise errors.UsageError(f"The name can't contain {shown}: {name!r}. Use a dash instead, such as "
                                "\"Workout 2026-10-25 Strength 25 min\".")
    if not name.strip() or name in (".", ".."):
        raise errors.UsageError(f"{name!r} isn't a name for a file.")
    if name.endswith((".", " ")):
        raise errors.UsageError(f"The name can't end with a dot or a space: {name!r}.")
    if name.split(".")[0].strip().casefold() in RESERVED_NAMES:
        raise errors.UsageError(f"{name!r} is a name Windows keeps for a device; choose another.")
    return name


def record_path(mp3):
    """The build record beside an MP3 (or .m4a, .wav): <name>.build.json."""
    return os.path.splitext(mp3)[0] + ".build.json"


def _when(text, fallback):
    """An ISO time from a build record as an aware datetime; `fallback` (a file's mtime) when it isn't one."""
    try:
        t = datetime.datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return datetime.datetime.fromtimestamp(fallback).astimezone()
    return t if t.tzinfo else t.astimezone()


def builds(workouts=None):
    """{build_id: {"folder", "name", "record", "mp3" (its path, or None when it isn't here), "elsewhere" (copied to a
    delivery folder, or made on the web app), "made_at"}}: every
    workout build here with an id, from the <name>.build.json records in the workout folders, newest first. What
    sync pairs with the web app's MP3s and keep_mp3 prunes."""
    root = workouts or paths.WORKOUTS
    found = []
    try:
        folders = sorted(os.listdir(root))
    except OSError:
        return {}
    for stem in folders:
        folder = os.path.join(root, stem)
        if stem in NOT_WORKOUTS or stem.startswith(".") or not os.path.isdir(folder):
            continue
        for f in sorted(os.listdir(folder)):
            if not f.endswith(".build.json"):
                continue
            record = os.path.join(folder, f)
            try:
                rec = fileio.read_json(record)
            except (OSError, errors.ContextError):
                continue
            build_id = rec.get("build_id")
            if not isinstance(build_id, str) or not re.fullmatch(r"[0-9a-f]{6,64}", build_id):
                continue
            name = f[:-len(".build.json")]
            mp3 = os.path.join(folder, name + ".mp3")
            # held elsewhere too: copied to a delivery folder, or made on the web app (which sync fetched it from)
            elsewhere = bool(rec.get("delivered_to")) or rec.get("reason") == WEB_CLIENT_KEPT
            found.append((_when(rec.get("started_at"), os.path.getmtime(record)), build_id,
                          {"folder": folder, "name": name, "record": record, "elsewhere": elsewhere,
                           "mp3": mp3 if os.path.isfile(mp3) else None}))
    found.sort(key=lambda x: x[0], reverse=True)
    out = {}
    for made_at, build_id, entry in found:
        out.setdefault(build_id, {**entry, "made_at": made_at})
    return out


def prune_mp3s(keep, workouts=None):
    """Remove the workout MP3s here past the newest `keep` (by when their builds ran), each only when it's held
    elsewhere too (a delivery folder has its copy, or the web app made it); one with no build record, or that never
    reached a delivery folder, is never touched. The removed paths."""
    removed = []
    held = [b for b in builds(workouts).values() if b["mp3"]]
    for b in held[keep:]:
        if not b["elsewhere"]:
            continue
        try:
            os.remove(b["mp3"])
            removed.append(b["mp3"])
        except FileNotFoundError:
            pass
    return removed


STEM = re.compile(r"^(\d{4}-\d{2}-\d{2}-[a-z0-9-]+?-\d+)(?:-(\d+))?$")   # <date>-<goal>-<minutes>, then -2, -3


def next_free(stem, taken):
    """The next of `stem`'s names (<date>-<goal>-<minutes>-2, -3, ...) not in `taken`."""
    m = STEM.match(stem)
    base, n = (m.group(1), int(m.group(2) or 1)) if m else (stem, 1)
    while True:
        n += 1
        name = f"{base}-{n}"
        if name not in taken:
            return name


def rename(stem, new, workouts=None):
    """Move workout folder `stem` to `new`, with the files named for it (its draft, brief and menu) and the paths in its
    build records; ContextError when `new` exists already. Nothing outside the folder names it: log lines and the told
    log carry the build id."""
    root = workouts or paths.WORKOUTS
    old_dir, new_dir = os.path.join(root, stem), os.path.join(root, new)
    if os.path.exists(new_dir):
        raise errors.ContextError(f"{paths.show(new_dir)} exists already.")
    os.rename(old_dir, new_dir)
    for f in sorted(os.listdir(new_dir)):
        path = os.path.join(new_dir, f)
        if f.startswith(stem + "."):
            os.rename(path, os.path.join(new_dir, new + f[len(stem):]))
        elif f.endswith(".build.json"):
            try:
                rec = fileio.read_json(path)
            except (OSError, errors.ContextError):
                continue
            for k in ("draft", "out"):
                v = rec.get(k)
                if isinstance(v, str):
                    v = v.replace(f"/{stem}/", f"/{new}/").replace(f"{os.sep}{stem}{os.sep}", f"{os.sep}{new}{os.sep}")
                    rec[k] = v.replace(f"/{stem}.draft", f"/{new}.draft").replace(f"{os.sep}{stem}.draft",
                                                                                 f"{os.sep}{new}.draft")
            fileio.write_json(path, rec)
    return new_dir
