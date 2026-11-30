"""How two copies of a listener's file come together (docs/sync-design.md): the kinds of data in me/ and the merge each
kind takes. Pure: it reads and writes nothing but the one marker below, so `sync`, a git merge driver and the web app
can all use it.

    kind(path)                      which kind a path (relative to me/, with /) is
    merge(path, base, here, there)  the merged bytes and what had to be settled, for a kind that merges; None for one
                                    that doesn't (a whole file, health.md)

`base` is the copy both sides last agreed on (None when there's none yet: a first sync), `here` this computer's,
`there` the hub's (the web app's). Where both sides changed the same thing, the hub's wins and the clash is named.
"""
import json
import os
import re
import tomllib
from typing import Callable, List, NamedTuple, Optional

HEALTH = "health.md"
LOG = "log.md"
# Edited by hand: merged section by section (Markdown) and setting by setting (TOML front matter, a .toml file)
SECTIONED = ("profile.md", "training.md", "content.md")
TOML_FILES = ("settings.toml", "movements.toml")
PERSONA = re.compile(r"coaches/[^./][^/]*/persona\.md")
# Worked out by a tool from other data, so never compared: the hub's copy is taken, and the tool writes it again
COMPUTED_SECTIONS = frozenset({"learned from you"})
# settings.toml's settings that belong to one computer: never taken from another copy
COMPUTER_ONLY = frozenset({"render", "deliver_to", "keep_mp3", "cloud_max_chars"})
# a told story is one entry whatever the web app adds to it later (its key words)
TOLD = "workouts/research/told.jsonl"
# while a health.md changed on both sides waits for the listener (me/web/, this computer's own)
HEALTH_CONFLICT = os.path.join("web", "health-conflict.json")
HEALTH_WAITS = ("health.md changed on this computer and on the web app since they last matched, so a limit may be "
                "missing here. Compare it with the web app's copy (me/{aside}), ask the listener which limits hold, "
                "write health.md to that, then run ./harmonicfitness sync --settled-health (backup --settled-health "
                "when it came from another computer's backup). No workout is planned or built until then.")


def kind(rel: str) -> str:
    """"health", "log", "lines" (a .jsonl log), "sections" (a hand-edited Markdown file), "toml", or "whole"
    (anything else: kept whole, the hub's copy winning a clash)."""
    if rel == HEALTH:
        return "health"
    if rel == LOG:
        return "log"
    if rel.endswith(".jsonl"):
        return "lines"
    if rel in SECTIONED or PERSONA.fullmatch(rel):
        return "sections"
    if rel in TOML_FILES:
        return "toml"
    return "whole"


def mergeable(rel: str) -> bool:
    return kind(rel) in ("log", "lines", "sections", "toml")


class Merged(NamedTuple):
    data: bytes
    clashes: List[str]   # what changed on both sides, settled by taking the hub's copy


def merge(rel: str, base: Optional[bytes], here: bytes, there: bytes) -> Optional[Merged]:
    """The merged file, or None for a kind that isn't merged (whole files, health.md)."""
    k = kind(rel)
    if k not in ("log", "lines", "sections", "toml"):
        return None
    if here == there or here == base:   # nothing to bring together: taken as it is, byte for byte
        return Merged(there, [])
    if there == base:
        return Merged(here, [])
    b = None if base is None else base.decode("utf-8", "replace")
    h, t = here.decode("utf-8", "replace"), there.decode("utf-8", "replace")
    clashes: List[str] = []
    if k == "lines":
        out = _join(merge_lines(_lines(b), _lines(h), _lines(t), _told_key if rel == TOLD else _same, clashes, rel))
    elif k == "toml":
        out = merge_toml(b, h, t, clashes, rel, computer_only=rel == "settings.toml")
    else:
        out = merge_markdown(b, h, t, clashes, rel, log=k == "log")
    return Merged(out.encode("utf-8"), clashes)


def take(b, h, t, label: str, clashes: List[str]):
    """One part of a file from three copies of it (None: absent). Changed on one side: that side's. Changed on both,
    the same way: that. Edited on one side and removed on the other: the edit is kept. Changed on both, differently: the
    hub's (`t`), and `label` is named in `clashes`."""
    if h == t:
        return h
    if h == b:
        return t
    if t == b:
        return h
    if h is None or t is None:
        return t if h is None else h
    clashes.append(label)
    return t


# ---- lines (the .jsonl logs, and the dash lines of log.md's Sessions and Feedback) ----------------------------------

def _lines(text: Optional[str]) -> List[str]:
    return [] if text is None else [line for line in text.split("\n") if line.strip()]


def _join(lines: List[str]) -> str:
    return "\n".join(lines) + ("\n" if lines else "")


def _same(line: str) -> str:
    return line


def _told_key(line: str) -> str:
    try:
        r = json.loads(line)
    except ValueError:
        return line
    return json.dumps([r.get("date"), r.get("title"), r.get("topic")]) if isinstance(r, dict) and r.get("title") else line


def merge_lines(base: List[str], here: List[str], there: List[str], key: Callable[[str], str] = _same,
                clashes: Optional[List[str]] = None, label: str = "") -> List[str]:
    """Each entry (by `key`) from three copies: one added on either side is kept, one removed on either side stays
    removed, one changed on one side takes that change, one changed differently on both takes the hub's. In the hub's
    order, then the entries only this computer has, in its order. Nothing added on either side is ever lost."""
    clashes = [] if clashes is None else clashes
    b, h, t = (_keyed(x, key) for x in (base, here, there))
    order = list(t) + [k for k in h if k not in t]
    out = []
    for k in order:
        got = take(b.get(k), h.get(k), t.get(k), f"{label}: {k[:60]}", clashes)
        if got is not None:
            out.append(got)
    return out


def _keyed(lines: List[str], key) -> dict:
    out = {}
    for line in lines:
        out.setdefault(key(line), line)
    return out


# ---- Markdown, by section ---------------------------------------------------------------------------------------------

def _heading(line: str) -> Optional[str]:
    s = line.strip()
    return s[3:].strip().casefold() if s.startswith("## ") else None


def _split_markdown(text: Optional[str]):
    """(front matter or None, the lines before the first ## heading, [(heading name, [lines from the heading on])])."""
    if text is None:
        return None, None, []
    front = None
    rest = text
    if text.startswith("+++\n"):
        end = text.find("\n+++\n", 4)
        if end != -1:
            front, rest = text[4:end + 1], text[end + 5:]
    lines = rest.split("\n")
    head, sections, current = [], [], None
    for line in lines:
        name = _heading(line)
        if name is not None:
            current = (name, [line])
            sections.append(current)
        elif current is None:
            head.append(line)
        else:
            current[1].append(line)
    return front, "\n".join(head), sections


def _session_key(line: str) -> str:
    m = re.search(r"\|\s*build:\s*([0-9a-f]{6,64})\s*$", line)
    return f"build {m.group(1)}" if m else line


def _feedback_key(line: str) -> str:
    # a rating ("- <date> (<N> min, build <id>): rated positive") replaces the one before it for the same workout
    tag, sep, rest = line.partition(": ")
    return f"{tag}: rated" if sep and rest.startswith("rated ") else line


def _merge_log_section(name: str, b: Optional[List[str]], h: Optional[List[str]], t: Optional[List[str]],
                       clashes: List[str]) -> Optional[List[str]]:
    """Sessions and Feedback, merged line by line: the heading and prose as the hub has them, then the merged dash
    lines (sessions by date)."""
    copies = [x for x in (t, h) if x is not None]
    frame = copies[0]
    dashes = lambda x: [line for line in (x or []) if line.startswith("- ")]
    key = _session_key if name == "sessions" else _feedback_key
    lines = merge_lines(dashes(b), dashes(h), dashes(t), key, clashes, f"log.md {name}")
    if name == "sessions":
        lines.sort(key=lambda line: line[2:12])   # each starts "- YYYY-MM-DD"; a stable sort keeps a day's order
    prose = [line for line in frame if not line.startswith("- ")]
    while len(prose) > 1 and not prose[-1].strip():
        prose.pop()
    return prose + lines + [""]


def merge_markdown(base: Optional[str], here: str, there: str, clashes: List[str], label: str,
                   log: bool = False) -> str:
    """A Markdown file with TOML front matter, merged: the front matter setting by setting, the text before the first
    heading as one part, each `## ` section as one part (log.md's Sessions and Feedback line by line), a computed
    section taken from the hub. Sections in the hub's order, then any only this computer has."""
    bf, bh, bs = _split_markdown(base)
    hf, hh, hs = _split_markdown(here)
    tf, th, ts = _split_markdown(there)
    front = None
    if hf is not None or tf is not None:
        front = merge_toml(bf, hf or "", tf or "", clashes, f"{label} settings")
    head = take(bh, hh, th, f"{label}: the opening", clashes)
    bd, hd, td = dict(bs), dict(hs), dict(ts)
    order = [n for n, _ in ts] + [n for n, _ in hs if n not in td]
    body = []
    for name in order:
        if name in COMPUTED_SECTIONS:
            got = td.get(name, hd.get(name))
        elif log and name in ("sessions", "feedback"):
            got = _merge_log_section(name, bd.get(name), hd.get(name), td.get(name), clashes)
        else:
            got = take(_section_text(bd.get(name)), _section_text(hd.get(name)), _section_text(td.get(name)),
                       f"{label}: ## {name}", clashes)
            got = None if got is None else got.split("\n")
        if got is not None:
            body.append(_section_text(got))
    text = (head or "").rstrip("\n")
    parts = [text] if text else []
    parts += [s.rstrip("\n") for s in body]
    out = "\n\n".join(parts) + "\n"
    return (f"+++\n{front}+++\n" if front is not None else "") + out


def _section_text(lines: Optional[List[str]]) -> Optional[str]:
    """A section's lines as text, trailing blank lines left out, so a blank line more or less isn't a change."""
    if lines is None:
        return None
    return "\n".join(lines).rstrip("\n").rstrip() + "\n"


# ---- TOML, setting by setting ------------------------------------------------------------------------------------------

_KEY = re.compile(r'^\s*([A-Za-z0-9_\-]+|"[^"]*")\s*=')
_TABLE = re.compile(r"^\s*(\[\[?)\s*([^\]]+?)\s*(\]\]?)\s*(#.*)?$")


def _balanced(text: str) -> bool:
    """Whether a value's brackets and triple quotes are closed (a value that runs over several lines isn't yet)."""
    if text.count('"""') % 2 or text.count("'''") % 2:
        return False
    plain = re.sub(r'"(?:\\.|[^"\\])*"|\'[^\']*\'', "", text)
    plain = re.sub(r"#.*", "", plain)
    return plain.count("[") <= plain.count("]") and plain.count("{") <= plain.count("}")


def toml_parts(text: Optional[str]):
    """(top-level settings, tables): each an ordered {key: its text, with the comment lines just above it}. A table
    ([x] or [[x]]) runs to the next table and is keyed by its header and its `name` (else its place among its kind)."""
    if text is None:
        return None, None
    top, tables, pending = {}, {}, []
    lines = text.split("\n")
    i, seen = 0, {}
    while i < len(lines):
        line = lines[i]
        table = _TABLE.match(line)
        if table and not _KEY.match(line):
            header = f"{table.group(1)}{table.group(2)}{table.group(3)}"
            seen[header] = seen.get(header, 0) + 1
            block = pending + [line]
            pending = []
            i += 1
            while i < len(lines) and not (_TABLE.match(lines[i]) and not _KEY.match(lines[i])):
                block.append(lines[i])
                i += 1
            while block and not block[-1].strip():
                block.pop()
            body = "\n".join(block)
            name = re.search(r'^\s*name\s*=\s*"([^"]*)"', body, re.M)
            k = f"{header} {name.group(1)}" if name else f"{header} #{seen[header]}"
            tables[k] = body
            continue
        m = _KEY.match(line)
        if m:
            block = pending + [line]
            pending = []
            while not _balanced("\n".join(block)) and i + 1 < len(lines):
                i += 1
                block.append(lines[i])
            top[m.group(1).strip('"')] = "\n".join(block)
        elif line.strip():
            pending.append(line)
        elif pending:
            pending.append(line)
        i += 1
    if pending and any(x.strip() for x in pending):
        top["# the end"] = "\n".join(pending).rstrip("\n")
    return top, tables


def _value(chunk: str) -> str:
    """A setting's text without its comment lines: two copies that differ only in a comment are the same setting."""
    return "\n".join(line for line in chunk.split("\n") if line.strip() and not line.lstrip().startswith("#"))


def merge_toml(base: Optional[str], here: str, there: str, clashes: List[str], label: str,
               computer_only: bool = False) -> str:
    """TOML merged setting by setting and table by table (three-way, the hub's winning a clash), top-level settings
    before any table. With `computer_only` (settings.toml), the settings that belong to one computer are always this
    computer's. If the result doesn't read as TOML, the hub's copy is taken whole."""
    bt, btab = toml_parts(base)
    ht, htab = toml_parts(here)
    tt, ttab = toml_parts(there)
    bt, btab = bt or {}, btab or {}
    out_top, out_tab = [], []
    for k in list(tt) + [k for k in ht if k not in tt]:
        if computer_only and k in COMPUTER_ONLY:
            got = ht.get(k)
        elif k in ht and k in tt and _value(ht[k]) == _value(tt[k]):   # the same setting, comments aside: the hub's
            got = tt[k]
        else:
            got = take(bt.get(k) if base is not None else None, ht.get(k), tt.get(k), f"{label}: {k}", clashes)
        if got is not None:
            out_top.append(got.rstrip("\n"))
    for k in list(ttab) + [k for k in htab if k not in ttab]:
        if k in htab and k in ttab and _value(htab[k]) == _value(ttab[k]):
            out_tab.append(ttab[k].rstrip("\n"))
            continue
        got = take(btab.get(k) if base is not None else None, htab.get(k), ttab.get(k), f"{label}: {k}", clashes)
        if got is not None:
            out_tab.append(got.rstrip("\n"))
    text = "\n".join(out_top)
    if out_tab:
        text += ("\n\n" if text else "") + "\n\n".join(out_tab)
    text = text.strip("\n") + "\n" if text.strip() else ""
    try:
        tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        if there != here:
            clashes.append(f"{label}: the whole file (the merge didn't read as TOML)")
        return there
    return text


# ---- health.md: never merged --------------------------------------------------------------------------------------------

def open_health_conflict(home: str) -> Optional[dict]:
    """What's open when health.md changed on this computer and on the web app and the listener hasn't said which
    limits hold ({"version", "aside"}), else None. While one is open no workout is briefed or built."""
    try:
        with open(os.path.join(home, HEALTH_CONFLICT), encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, ValueError):
        return None
    return got if isinstance(got, dict) else {}


# ---- as git's merge driver, for several computers that share a private repo and no account ------------------------

GIT_DRIVER = "hf"   # the merge driver's name in me/.gitattributes and me/.git/config
# what merges by kind in a repo (me/.gitattributes); health.md is never merged by git either
GITATTRIBUTES = ("# How two computers' changes come together when ./harmonicfitness backup pulls (docs/sync-design.md):",
                 f"log.md merge={GIT_DRIVER}", f"*.jsonl merge={GIT_DRIVER}", f"profile.md merge={GIT_DRIVER}",
                 f"training.md merge={GIT_DRIVER}", f"content.md merge={GIT_DRIVER}",
                 f"settings.toml merge={GIT_DRIVER}", f"movements.toml merge={GIT_DRIVER}",
                 f"coaches/*/persona.md merge={GIT_DRIVER}", "health.md -merge")


def main(argv=None):
    """git's merge driver (merge.hf.driver = ./harmonicfitness merge-file %O %A %B %P): the copy both computers last
    agreed on, this computer's, the one being pulled, and the file's path. The merge is written over this computer's
    copy; where both changed the same thing the pulled copy wins, and this computer's is saved in
    web/conflicts/<date>-<time>/. Exit 0 when merged, 1 for a file no machine merges (health.md), which git then
    leaves for the listener."""
    import datetime
    import sys
    import cli   # the command only: the library never loads cli
    ap = cli.ArgumentParser(prog="harmonicfitness merge-file", description=main.__doc__)
    ap.add_argument("base")
    ap.add_argument("ours")
    ap.add_argument("theirs")
    ap.add_argument("path")
    args = ap.parse_args(argv)
    def read(path):
        with open(path, "rb") as f:
            return f.read()
    base = read(args.base)
    merged = merge(args.path.replace(os.sep, "/"), base or None, read(args.ours), read(args.theirs))
    if merged is None:
        return 1
    import fileio
    if merged.clashes:   # git runs a driver at the repo's top, me/: this computer's copy goes beside it
        aside = os.path.join("web", "conflicts", datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S"), args.path)
        fileio.atomic_write(aside, read(args.ours))
        print(f"{args.path}: changed differently on both computers, so the other computer's was kept for "
              f"{', '.join(merged.clashes)}; this computer's copy is in me/{aside}.", file=sys.stderr)
    fileio.atomic_write(args.ours, merged.data)
    return 0

