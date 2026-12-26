"""Bring a context folder (me/, or HARMONICFITNESS_HOME) up to the format this engine reads.

Each context file names its format in front matter (`schema`, see context.py).
After pulling a major release, run this once: it backs up every file it will change
to me/.backup-<date and time>/, applies each step from the file's schema up to the
current one, runs the folder steps that are still due, and then checks the folder.
Run it again and it changes nothing.

    ./harmonicfitness migrate             # migrate, with a backup
    ./harmonicfitness migrate --dry-run   # say what would change, change nothing

This engine reads context schema 6 (HarmonicFitness 0.12.0 and later) and coach schema 5. Support for older
folders was removed: a file at an older schema stops migrate, which says to start again from me.example/
(./harmonicfitness setup) or to ask on GitHub.

Its steps are folder steps with no schema change; each runs whenever it still has something to do, so a run that
stopped halfway finishes on the next:
    Strays: a setting still in profile.md whose home is another of the four files (training.md, content.md,
        settings.toml) moves to that file, or is dropped when that file already sets it (its value was the one in
        effect). A profile.md written as one file, with none of the other three there, splits into the four.
    The reserve's old name (HarmonicFitness 0.14): before 0.10.2 the reserve was research/pantry/ and told.jsonl
        named a piece under `pantry`; each sheet moves into research/reserve/ (one already there by that name was
        the one read, so the pantry's copy goes to the backup unless it's the same), and each `pantry` key becomes
        `reserve`.
    Coaches (HarmonicFitness 0.15.0): personas/ becomes coaches/; each local coach of the listener's own moves to
        coaches/.archive/ (local coaches are now the eight HarmonicFitness ships, and a voice of one's own is a web
        coach); and an unmade copy of a stock web coach (still pending design) goes to the backup, since the
        engine ships them now. A made one stays and is used over the stock copy. me/.gitignore's personas/ rules
        become coaches/ rules, and it keeps each web coach's sample.mp3 and leaves out auditions in progress.
    Topics (HarmonicFitness 0.35.0, so the web client, which can't migrate, still reads a folder from before it):
        content.md's [[interests]] rows become lines under `## Topics` ("- name: detail"), leaving out the rows
        that named a way of telling (video, news, puzzle, trivia: the formats in knowledge/content.toml cover
        those). The old content.md goes to the backup as content.md.before-topics.
"""
import filecmp
import json
import os
import re
import shutil
import sys
import time
import tomllib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cli  # noqa: E402
import errors  # noqa: E402
import check  # noqa: E402
import context  # noqa: E402
import store  # noqa: E402
import fileio  # noqa: E402
import frontmatter  # noqa: E402
import locks  # noqa: E402
import paths  # noqa: E402
import syncrules  # noqa: E402
from paths import show  # noqa: E402


# The settings each split file writes, in order, and the comment above each (the template's words).
PART_KEYS = {
    "profile.md": ("name", "experience"),
    "training.md": ("likes", "dislikes", "kits"),
    "content.md": ("youtube_favorites", "puzzles", "interests", "feeds"),
    "settings.toml": ("setup", "render", "cloud_max_chars", "deliver_to", "words_per_minute"),
}
PART_COMMENTS = {
    "name": "What the coach calls you: a first name or nickname, said in the welcome, at the hardest set and at "
            "the sign-off. Empty means no name.",
    "experience": context.SETTINGS_COMMENTS["experience"],
    "likes": context.SETTINGS_COMMENTS["likes"],
    "dislikes": context.SETTINGS_COMMENTS["dislikes"],
    "kits": "Equipment kits a session can be planned with: a name and the equipment ids you have there "
            "(./harmonicfitness movements lists them); the first is the default. For free weights, add the weights you "
            "have, lightest to heaviest, and their unit, such as weights = { dumbbells = [10, 15, 20] } and "
            "unit = \"lb\".",
    "youtube_favorites": context.SETTINGS_COMMENTS["youtube_favorites"],
    "puzzles": context.SETTINGS_COMMENTS["puzzles"],
    "interests": "What the filler between exercises rotates through: [[interests]] rows, each a name, its slot "
                 "(today, science, deep_dive, quiz, delight or learn; knowledge/content.toml) and a detail for "
                 "research. Within a slot, the one told longest ago comes next. Without any rows, "
                 "knowledge/content.toml's defaults.",
    "feeds": context.SETTINGS_COMMENTS["feeds"],
    "setup": "\"quick\" until the second half of setup is done (interests, feeds, delivery, your own coach): until "
             "then ./harmonicfitness check lists what's left as notes. Say \"finish setting me up\" to do it.",
    "render": "The audio routes to try, in order (local, fish, elevenlabs, gemini, inworld or openrouter), when the coach doesn't settle it: a local coach always renders on this computer, and a web coach always speaks through its own service, with its key in me/.env.",
    "cloud_max_chars": "The most characters one web build may send to a voice service; a build over it stops "
                       "before sending (30000, the default, is a 40-minute workout with room for retakes).",
    "deliver_to": context.SETTINGS_COMMENTS["deliver_to"],
    "words_per_minute": context.SETTINGS_COMMENTS["words_per_minute"],
}
PART_INTROS = {
    "training.md": "# Training\n\nHow you train: your kits and weights, the movements you like and dislike (the "
                   "settings above), and your usual session. Every workout reads this; update it when your "
                   "equipment or preferences change.\n",
    "content.md": "# Content\n\nWhat fills the rests between exercises: interests, feeds, YouTube channels and "
                  "puzzles (the settings above), and the topics and taste below. Research reads this before each "
                  "workout.\n",
}
SETTINGS_HEADER = ("# HarmonicFitness's settings for this listener: the setup stage, how audio is made, a web build's "
                   "ceiling, where finished MP3s go, and the speaking rate. The tools read them; setup writes them.")
PROFILE_NOTE = ("Your details are in four files, by how often each changes: this one (who you are), `training.md` "
                "(kits, likes and dislikes, your usual session), `content.md` (interests, feeds and taste, for the "
                "stories) and `settings.toml` (delivery, audio and setup). Injuries are in `health.md`, and the "
                "workout log and feedback in `log.md`.")
STALE_PREFIXES = ("The settings the tools read", "Claude reads this before every workout")


def _dump_part(name, settings):
    keys = list(PART_KEYS[name]) + [k for k in settings if k not in PART_KEYS[name]]
    plain = [k for k in keys if k in settings and not (isinstance(settings[k], list) and settings[k]
                                                         and isinstance(settings[k][0], dict))]
    tables = [k for k in keys if k not in plain and (k in settings or k in ("kits", "interests", "feeds"))]
    return frontmatter.dump_block({k: settings[k] for k in plain}, arrays={k: settings.get(k) or [] for k in tables},
                                  comments=PART_COMMENTS)


def split_profile_text(text):
    """{file name: text} for a schema-6 profile.md written as one file: the four files it splits into."""
    settings, rest = frontmatter.front(text)
    groups = {name: {} for name in context.PROFILE_PARTS}
    for k, v in settings.items():
        if k != "schema":
            groups[context.SETTING_HOMES.get(k, "profile.md")][k] = v
    prose = {name: [] for name in context.PROFILE_PARTS}
    where = "profile.md"
    for ln in rest.splitlines(keepends=True):
        if ln.startswith("## "):
            where = context.PROSE_HOMES.get(ln[3:].strip().lower(), "profile.md")
        elif where == "profile.md" and ln.startswith(STALE_PREFIXES):
            ln = "" if ln.startswith(STALE_PREFIXES[1]) else PROFILE_NOTE + "\n"
        prose[where].append(ln)
    out = {}
    for name in context.PROFILE_PARTS:
        block = f"schema = {store.SCHEMA}\n" + _dump_part(name, groups[name])
        tomllib.loads(block)   # never write a block that doesn't parse
        if name == "settings.toml":
            out[name] = f"{SETTINGS_HEADER}\n{block}\n"
            continue
        body = re.sub(r"\n{3,}", "\n\n", "".join(prose[name]))
        if name in PART_INTROS:
            body = PART_INTROS[name] + ("\n" + body.lstrip("\n") if body.strip() else "")
        out[name] = frontmatter.wrap(block, body)
    return out


def split_profile(home):
    """Write training.md, content.md and settings.toml from a profile.md written as one file, and profile.md
    with what stays."""
    path = os.path.join(home, "profile.md")
    with open(path, encoding="utf-8") as f:
        parts = split_profile_text(f.read())
    for name, text in parts.items():
        fileio.atomic_write(os.path.join(home, name), text)


GITIGNORE_ADD_PERSONA_5 = ("# Each web coach's approved sample is kept (archived ones too); auditions in progress, "
                           "and a make between saving a voice and writing the coach, are not.",
                           "!coaches/*/sample.mp3", "!coaches/.archive/*/sample.mp3", "coaches/.auditions/",
                           "coaches/*/.made.json", "coaches/*/.made.wav")

GITIGNORE_ADD_WEB = ("# This computer's own: copies pulled from the web app, sync conflicts and the last sync's record.",
                     "web/")   # 0.45.0: ./harmonicfitness pull and sync keep their files in me/web/
GITIGNORE_ADD_LOCKS = ("# The lock files the tools hold while they change a record (log.md, told.jsonl, builds.jsonl).",
                       "*.lock")   # in the template since 0.5.4; a folder older than that may lack it


GITIGNORE_ADD_THIS_COMPUTER = ("# This computer's own settings (audio routes, delivery folders, MP3s kept): never "
                               "backed up.", "this-computer.toml")   # 0.101.0
COMPUTER_ORDER = ("render", "deliver_to", "keep_mp3", "cloud_max_chars")
THIS_COMPUTER_HEAD = ("# This computer's own settings: never synced to the web app or backed up, so each computer keeps "
                      "its own audio routes, delivery folders and recordings. The listener's other settings are in "
                      "settings.toml.")


def computer_settings_due(home):
    """The settings in settings.toml that belong to one computer (0.101.0 moves them to this-computer.toml)."""
    try:
        with open(os.path.join(home, "settings.toml"), "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return []
    return [k for k in COMPUTER_ORDER if k in data]


def move_computer_settings(home, backup):
    """Move render, deliver_to, keep_mp3 and cloud_max_chars (each with the comment above it) from settings.toml to
    this-computer.toml. One already in this-computer.toml stays there (it was the one in effect), and settings.toml's
    is dropped."""
    settings, mine = os.path.join(home, "settings.toml"), os.path.join(home, context.THIS_COMPUTER)
    for f in (settings, mine):
        if os.path.exists(f):
            shutil.copy2(f, os.path.join(backup, os.path.basename(f)))
    with open(settings, encoding="utf-8") as f:
        text = f.read()
    top, _ = syncrules.toml_parts(text)
    have = context.computer_settings(mine)
    moved = []
    for k in COMPUTER_ORDER:
        if k in top:
            text = text.replace(top[k] + "\n", "", 1) if top[k] + "\n" in text else text.replace(top[k], "", 1)
            if k not in have:
                moved.append(top[k].strip("\n"))
    tail = top.get("# the end", "")
    if "keep_mp3" in tail:   # the template's note on keep_mp3, written as a comment
        text = text.replace(tail + "\n", "", 1) if tail + "\n" in text else text.replace(tail, "", 1)
        moved.append(tail.strip("\n"))
    if os.path.exists(mine):
        with open(mine, encoding="utf-8") as f:
            start = f.read().rstrip("\n")
    else:
        start = THIS_COMPUTER_HEAD
    fileio.atomic_write(mine, "\n".join([start] + moved) + "\n")
    fileio.atomic_write(settings, text.rstrip("\n") + "\n")
    update_gitignore(home, GITIGNORE_ADD_THIS_COMPUTER)


def update_gitignore(home, add_lines):
    """Add the rules in `add_lines` that me/.gitignore lacks (and the comment introducing them, once).
    Returns whether anything was added; a folder with no .gitignore is left alone."""
    path = os.path.join(home, ".gitignore")
    try:
        with open(path, encoding="utf-8") as f:
            have = f.read()
    except FileNotFoundError:
        return False
    lines = [ln.strip() for ln in have.splitlines()]
    missing = [ln for ln in add_lines if not ln.startswith("#") and ln not in lines]
    if not missing:
        return False
    add = [ln for ln in add_lines if ln in missing or (ln.startswith("#") and ln not in lines)]
    fileio.atomic_write(path, have + ("" if have.endswith("\n") else "\n") + "\n".join(add) + "\n")
    return True


def _research(home):
    return os.path.join(home, "workouts", "research")


def _told_lines(home):
    """told.jsonl's lines, each kept as it is, and whether any record still names a piece under `pantry`."""
    try:
        with open(os.path.join(_research(home), "told.jsonl"), encoding="utf-8") as f:
            lines = f.readlines()
    except FileNotFoundError:
        return [], False
    old = any("pantry" in (fileio.jsonl_record(line) or {}) for line in lines)
    return lines, old


def pantry_due(home):
    """What retiring the reserve's old name (before 0.10.2) still has to do, as lines to print; empty when nothing."""
    out = []
    old = os.path.join(_research(home), "pantry")
    if os.path.isdir(old):
        out.append(f"research/pantry/ ({len(os.listdir(old))} file(s)) moves into research/reserve/")
    if _told_lines(home)[1]:
        out.append("told.jsonl's `pantry` keys become `reserve`")
    return out


def retire_pantry(home, backup):
    """research/pantry/ into research/reserve/, never overwriting: a file the reserve already has by that name
    (the one the tools read) stays, and the pantry's copy goes to `backup` unless it's the same. Then each
    told.jsonl record's `pantry` key becomes `reserve` (told.jsonl is backed up first; damaged lines kept)."""
    old, new = os.path.join(_research(home), "pantry"), os.path.join(_research(home), "reserve")
    if os.path.isdir(old):
        os.makedirs(new, exist_ok=True)
        for name in sorted(os.listdir(old)):
            src, dst = os.path.join(old, name), os.path.join(new, name)
            if not os.path.exists(dst):
                shutil.move(src, dst)
            elif os.path.isfile(src) and os.path.isfile(dst) and filecmp.cmp(src, dst, shallow=False):
                os.remove(src)
            else:
                kept = os.path.join(backup, "research", "pantry", name)
                os.makedirs(os.path.dirname(kept), exist_ok=True)
                shutil.move(src, kept)
        os.rmdir(old)
    if not _told_lines(home)[1]:
        return
    told = os.path.join(_research(home), "told.jsonl")
    with locks.file_lock(told):   # no content log appends while the file is rewritten
        lines, _ = _told_lines(home)
        os.makedirs(os.path.join(backup, "research"), exist_ok=True)
        shutil.copy2(told, os.path.join(backup, "research", "told.jsonl"))
        out = []
        for line in lines:
            rec = fileio.jsonl_record(line)   # a damaged line is kept as it is
            if rec is not None and "pantry" in rec:
                slug = rec.get("reserve") or rec["pantry"]
                rec = {("reserve" if k == "pantry" else k): (slug if k == "pantry" else v)
                       for k, v in rec.items() if k != "reserve"}
                line = json.dumps(rec, ensure_ascii=False) + "\n"
            out.append(line)
        fileio.atomic_write(told, "".join(out))


def coach_root(home=None):
    """The listener's coach folder: coaches/, or personas/ in a folder from before 0.15.0 not migrated yet."""
    home = home or paths.HOME
    new, old = os.path.join(home, "coaches"), os.path.join(home, "personas")
    return old if os.path.isdir(old) and not os.path.isdir(new) else new


def persona_files(home=None):
    """Every coach file: coaches/<coach>/persona.md and coaches/.archive/<coach>/persona.md (not auditions), and
    the same under personas/ in a folder from before 0.15.0."""
    import personas
    home = home or paths.HOME
    folders = [os.path.join(home, n) for n in ("coaches", "personas")]
    return [os.path.join(where, d, "persona.md") for folder in folders
            for where in (folder, os.path.join(folder, ".archive")) for d in personas.persona_dirs(where)]


def _stock_web_names():
    import personas
    return {p.name.lower() for p in personas.load_all(paths.SHIPPED) if p.is_web}


def _coach_settings(path):
    """A persona.md's settings, or None when it can't be read (missing, not UTF-8, a block that won't parse)."""
    try:
        return frontmatter.front(store.read_raw(path, "coach"))[0]
    except (*errors.PROBLEMS, OSError, ValueError):   # UnicodeDecodeError is a ValueError
        return None


def acting(steps):
    """coaches_due's steps that change something: an unreadable coach is only reported."""
    return [s for s in steps if s[0] != "unreadable"]


def coaches_due(home):
    """0.15.0's coaches step: [(what, folder name)] still to do: ("rename", "personas"), ("archive", <coach>)
    for a local coach of the listener's own, ("stock", <coach>) for an unmade copy of a stock web coach; and
    ("unreadable", <coach>) for a persona.md that can't be read, left as it is and reported (acting() drops it)."""
    import personas
    out = []
    if os.path.isdir(os.path.join(home, "personas")):
        out.append(("rename", "personas"))
    root = coach_root(home)
    stock = _stock_web_names()
    for d in personas.persona_dirs(root):
        settings = _coach_settings(os.path.join(root, d, "persona.md"))
        if settings is None:
            out.append(("unreadable", d))
            continue
        if str(settings.get("kind") or "local").strip().casefold() == "local":
            out.append(("archive", d))
        elif settings.get("pending") and not settings.get("voice_id") \
                and str(settings.get("name") or "").lower() in stock:
            out.append(("stock", d))
    return out


def coaches_lines(due):
    names = {"rename": "personas/ becomes coaches/ (its new name)",
             "archive": "coaches/{}: a local coach of your own, archived (local coaches are now the eight HarmonicFitness "
                        "ships; a voice of your own is a web coach)",
             "stock": "coaches/{}: a stock web coach not made yet, now shipped with HarmonicFitness (moved to the backup)",
             "unreadable": "coaches/{}: its persona.md can't be read, so it's left as it is (./harmonicfitness check "
                           "says why)"}
    return [names[what].format(d) for what, d in due]


def rename_coaches(home):
    """personas/ to coaches/. With both there (a copy of the engine that ran before migrating), each coach not
    in coaches/ moves across; the rest stay in personas/ to sort by hand. Returns whether personas/ is gone."""
    old, new = os.path.join(home, "personas"), os.path.join(home, "coaches")
    if not os.path.isdir(old):
        return True
    if not os.path.exists(new):
        os.replace(old, new)
        return True
    for d in os.listdir(old):
        if not os.path.exists(os.path.join(new, d)):
            shutil.move(os.path.join(old, d), os.path.join(new, d))
    if not os.listdir(old):
        os.rmdir(old)
        return True
    return False


def settle_coaches(home, backup):
    """Archive the listener's own local coaches and set aside unmade stock web coaches (coaches_due)."""
    root = os.path.join(home, "coaches")
    for what, d in coaches_due(home):
        src = os.path.join(root, d)
        if what == "archive":
            base = os.path.join(root, ".archive")
            dest, n = os.path.join(base, d), 2
            while os.path.exists(dest):
                dest, n = os.path.join(base, f"{d}-{n}"), n + 1
            os.makedirs(base, exist_ok=True)
            shutil.move(src, dest)
        elif what == "stock":
            dest = os.path.join(backup, "coaches", d)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.move(src, dest)


def rename_gitignore(home):
    """me/.gitignore's personas/ rules as coaches/ rules."""
    path = os.path.join(home, ".gitignore")
    if not os.path.exists(path):
        return False
    with open(path, encoding="utf-8") as f:
        have = f.read()
    new = re.sub(r"(?m)^(!?)personas/", r"\1coaches/", have)
    if new != have:
        fileio.atomic_write(path, new)
    return new != have


def _schema_check(path, current, what):
    """Stop on a file this engine can't read: not UTF-8, newer than it, or older than it (no steps up remain)."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
    except (OSError, UnicodeError) as e:
        raise errors.MigrateError(f"{show(path)} can't be read as UTF-8 text ({e}); save it as UTF-8 and "
                                  "run ./harmonicfitness migrate again.") from e
    found = store.schema_of(text, path)
    if found > current:
        raise errors.MigrateError(f"{show(path)} is schema {found}, newer than this engine (schema "
                                  f"{current}). Pull the latest HarmonicFitness instead of migrating.")
    if found < current:
        raise errors.MigrateError(f"{show(path)} is schema {found}; this engine reads {what} at schema {current} "
                                  f"only. {store.OLDER}")


def check_schemas():
    """Stop on any context or coach file at a schema other than this engine's (coach files are at
    store.PERSONA_SCHEMA)."""
    for path in context.files():
        if os.path.exists(path):
            _schema_check(path, store.SCHEMA, "the context files")
    for path in persona_files():
        _schema_check(path, store.PERSONA_SCHEMA, "coach files")


def strays(home):
    """The settings still in profile.md whose home is another of the four files: a folder that never split, or
    a split that stopped halfway."""
    path = os.path.join(home, "profile.md")
    if not os.path.exists(path):
        return []
    settings, _ = store.split(path, store.read_raw(path))
    return [k for k in settings if context.SETTING_HOMES.get(k, "profile.md") != "profile.md"]


def move_strays(home):
    """On a folder already split, move each stray setting out of profile.md: into its home file when that file
    doesn't set it, else dropped (the home file's value is the one in effect, as context.profile reads them).
    Prose stays where it is."""
    path = os.path.join(home, "profile.md")
    text = store.read_raw(path)
    settings, rest = frontmatter.front(text)
    stray = [k for k in settings if context.SETTING_HOMES.get(k, "profile.md") != "profile.md"]
    for key in stray:
        home_name = context.SETTING_HOMES[key]
        dest = os.path.join(home, home_name)
        have = store.split(dest, store.read_raw(dest))[0] if os.path.exists(dest) else {}
        if key not in have:
            line = f"{key} = {frontmatter.toml_value(settings[key])}"
            comment = f"# {PART_COMMENTS[key]}\n" if key in PART_COMMENTS else ""
            if home_name.endswith(".toml"):
                body = store.read_raw(dest) if os.path.exists(dest) else f"{SETTINGS_HEADER}\nschema = {store.SCHEMA}\n"
                fileio.atomic_write(dest, body.rstrip("\n") + f"\n{comment}{line}\n")
            else:
                dest_text = (store.read_raw(dest) if os.path.exists(dest)
                             else frontmatter.wrap(f"schema = {store.SCHEMA}"))
                m = frontmatter.TOML_FRONT_RE.match(dest_text)
                block = m.group(1).rstrip("\n") + f"\n{comment}{line}"
                fileio.atomic_write(dest, frontmatter.wrap(block, dest_text[m.end():]))
        settings.pop(key)
    m = frontmatter.TOML_FRONT_RE.match(text)
    block = m.group(1)
    for key in stray:   # drop the stray's lines (and a comment line just above it) from profile.md's block
        block = re.sub(rf"(?m)(^#[^\n]*\n)?^{re.escape(key)}\s*=.*\n", "", block, count=1)
        block = re.sub(rf"(?ms)^\[\[{re.escape(key)}\]\]\n.*?(?=^\[\[|\Z)", "", block)
    fileio.atomic_write(path, frontmatter.wrap(block, text[m.end():]))


TOPICS_INTRO = "I like to stay current on and learn about:"


def _content_md(home):
    return os.path.join(home, "content.md")


def topics_due(home):
    """What turning [[interests]] into ## Topics lines (0.35.0) still has to do, as lines to print."""
    path = _content_md(home)
    if not os.path.exists(path):
        return []
    try:
        settings, _ = frontmatter.front(store.read_raw(path))
    except errors.PROBLEMS:
        return []   # a block that won't parse is check's to report
    if "interests" not in settings:
        return []
    n = len(context.table_list(settings["interests"]))
    return [f"content.md: {n} [[interests]] row(s) become lines under ## Topics"]


def topic_lines(settings):
    """The `- name: detail` lines for the old [[interests]] rows, leaving out those that named a way of telling."""
    out = []
    for name, _, detail in context.interests(context.Profile(settings, "")):
        if name.casefold() not in context.FORMAT_WORDS:
            out.append(f"- {name}: {detail}" if detail else f"- {name}")
    return out


def convert_interests(home, backup):
    """content.md's [[interests]] rows become lines under `## Topics` (made before the first section when it's
    missing; a name already there isn't added twice), and the rows leave its settings block. Backed up first."""
    path = _content_md(home)
    text = store.read_raw(path)
    m = frontmatter.TOML_FRONT_RE.match(text)
    settings, _ = frontmatter.front(text)
    os.makedirs(backup, exist_ok=True)
    shutil.copy2(path, os.path.join(backup, "content.md.before-topics"))
    block = m.group(1)
    block = re.sub(r"(?ms)^\[\[interests\]\][^\n]*\n.*?(?=^\[|^#|\Z)", "", block)
    block = re.sub(r"(?ms)^\[interests\][^\n]*\n.*?(?=^\[|^#|\Z)", "", block)
    block = re.sub(r"(?m)^interests\s*=.*\n", "", block)
    block = re.sub(r"(?m)^# What the filler between exercises rotates through.*\n", "", block)
    block = re.sub(r"\n{3,}", "\n\n", block)
    try:
        tomllib.loads(block)
    except tomllib.TOMLDecodeError as e:
        raise errors.MigrateError(f"{show(path)}: couldn't take [[interests]] out of its settings cleanly ({e}); "
                                  "move them by hand to lines under ## Topics") from e
    rest = text[m.end():]
    have = {t.name.casefold() for t in (context.topic_line(line) for _, line in frontmatter.section(rest, "Topics")) if t}
    lines = [x for x in topic_lines(settings)
             if context.topic_line(x).name.casefold() not in have]
    rest_lines = rest.split("\n")
    idx = frontmatter.heading_index(rest_lines, "Topics")
    if idx is not None:
        end = next((j for j in range(idx + 1, len(rest_lines)) if frontmatter.heading(rest_lines[j]) is not None),
                   len(rest_lines))
        while end > idx + 1 and not rest_lines[end - 1].strip():
            end -= 1
        rest_lines[end:end] = lines
    else:
        at = next((i for i, line in enumerate(rest_lines) if line.startswith("## ")), len(rest_lines))
        rest_lines[at:at] = ["## Topics", TOPICS_INTRO, *lines, ""]
    fileio.atomic_write(path, frontmatter.wrap(block.rstrip("\n"), "\n".join(rest_lines)))


def folder_steps_due(home):
    """(the stray settings a split would move, what retiring the reserve's old name would do, what the coaches
    step would do, what the topics step would do, the settings that move to this-computer.toml)."""
    return strays(home), pantry_due(home), coaches_due(home), topics_due(home), computer_settings_due(home)


def migrate(dry_run=False, stamp=None):
    """Run the folder steps still due, after stopping on any file at another schema. Returns (backup folder or
    None, [changed paths])."""
    check_schemas()
    home = paths.HOME
    stray, pantry, coach_steps, topic_steps, mine = folder_steps_due(home)
    coach_steps = acting(coach_steps)
    if dry_run or not (stray or pantry or coach_steps or topic_steps or mine):
        return None, []
    backup = os.path.join(home, f".backup-{stamp or time.strftime('%Y%m%d-%H%M%S')}")
    os.makedirs(backup, exist_ok=True)
    if os.path.exists(os.path.join(home, ".gitignore")):
        shutil.copy2(os.path.join(home, ".gitignore"), os.path.join(backup, ".gitignore"))
    if coach_steps:   # first, so every later step finds the coaches in coaches/
        rename_coaches(home)
    changed = []
    if stray:
        # the split rewrites every part, so each one there is backed up first. A profile.md written as one file
        # (none of the other three there) splits; otherwise each stray moves to its home file, or is dropped
        # when the home file sets it (the home file's value was the one in effect).
        for name in context.PROFILE_PARTS:
            if os.path.exists(os.path.join(home, name)):
                shutil.copy2(os.path.join(home, name), os.path.join(backup, name))
        unsplit = not any(os.path.exists(os.path.join(home, n)) for n in context.PROFILE_PARTS[1:])
        (split_profile if unsplit else move_strays)(home)
        changed += [os.path.join(home, n) for n in context.PROFILE_PARTS]
    if pantry:
        retire_pantry(home, backup)
    if coach_steps:
        settle_coaches(home, backup)
    if topics_due(home):   # after the split, which may have just written content.md's [[interests]]
        convert_interests(home, backup)
        if _content_md(home) not in changed:
            changed.append(_content_md(home))
    if mine:   # after the split, which may have just written settings.toml
        move_computer_settings(home, backup)
        changed += [os.path.join(home, "settings.toml"), os.path.join(home, context.THIS_COMPUTER)]
    rename_gitignore(home)
    update_gitignore(home, GITIGNORE_ADD_PERSONA_5)
    return backup, changed


def main(argv=None):
    ap = cli.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true", help="say what would change; change nothing")
    args = ap.parse_args(argv)
    missing = [p for p in context.files() if not os.path.exists(p)]
    if len(missing) == len(context.files()):
        raise errors.MigrateError(f"No context files in {show(paths.HOME)}. A new copy starts with ./harmonicfitness setup.")

    check_schemas()
    if not args.dry_run and update_gitignore(paths.HOME, GITIGNORE_ADD_LOCKS):
        print(f"{show(os.path.join(paths.HOME, '.gitignore'))}: added *.lock (lock files never go into a backup).")
    if not args.dry_run and update_gitignore(paths.HOME, GITIGNORE_ADD_WEB):
        print(f"{show(os.path.join(paths.HOME, '.gitignore'))}: added web/ (pulls and syncs are this computer's own).")
    stray, pantry, coach_steps, topic_steps, mine = folder_steps_due(paths.HOME)
    for line in coaches_lines([s for s in coach_steps if s not in acting(coach_steps)]):
        print(line, file=sys.stderr)   # an unreadable coach: reported, never moved
    coach_steps = acting(coach_steps)
    if not (stray or pantry or coach_steps or topic_steps or mine):
        print(f"{show(paths.HOME)} is already at schema {store.SCHEMA}; nothing to do.")
    else:
        if stray:
            print(f"profile.md: {', '.join(stray)} move to their home files (training.md, content.md, settings.toml)")
        for line in pantry:
            print(line)
        for line in coaches_lines(coach_steps):
            print(line)
        for line in topic_steps:
            print(line)
        if mine:
            print(f"settings.toml: {', '.join(mine)} move to this-computer.toml (this computer's own: never synced or "
                  "backed up)")
        if args.dry_run:
            print("Dry run: nothing changed.")
            return cli.OK
        backup, _ = migrate()
        print(f"Backed up the originals to {show(backup)}.")

    issues = check.check()
    for issue in issues:
        print("  " + check.describe(issue))
    if any(not i.note for i in issues):
        print("Migrated, but the lines above need a look (./harmonicfitness check lists them again).", file=sys.stderr)
        return cli.ISSUES
    print("Every context file reads as this engine expects.")
    return cli.OK


if __name__ == "__main__":
    sys.exit(cli.run(main))
