"""`./harmonicfitness check`: everything in the context folder the tools can't read or that's still to fill in.

Issues (exit 1) are what stops a tool or applies no rule: a settings block that won't parse or doesn't close,
a [[limits]] row that can't be read, a feed with no value, a coach with no voice or clip. Notes are worth
knowing but break nothing: a stand-in coach, no delivery folder, what the quick start left for later. The
context files themselves are read and written only through tools/context.py; this module only looks."""
import difflib
import os
import re
import sys
import tomllib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog  # noqa: E402
import cli  # noqa: E402
import errors  # noqa: E402
import paths  # noqa: E402
from paths import show  # noqa: E402
from context import (FEED_KINDS, HANDLE_KEYS, PROFILE_PARTS, SETTING_HOMES, Issue,  # noqa: E402
                     delivery_patterns, experience, feed_key, feed_sources, kits, listener_name,
                     part_paths, persona, profile, route_issues,
                     scalar_problems, shape_problems, SHAPED, str_list, table_list, topics, files as context_files)
from context import _names, kit_problems, kit_weight_table  # noqa: E402
from frontmatter import body, front, placeholder, section, unfilled  # noqa: E402
from sessionlog import Session, parse_session  # noqa: E402
from store import SCHEMA, read_raw, schema_of, schema_problem, split  # noqa: E402
from frontmatter import heading_index  # noqa: E402
from syncrules import COMPUTER_ONLY  # noqa: E402
from health import Health, _limit_row, cleared_rows, clinician_avoids, limit_rows, prose_injury_gap  # noqa: E402


def _catalog():
    """The movement catalog, or None when it can't load (its own check says what's wrong)."""
    try:
        return catalog.default()
    except (*errors.PROBLEMS, ValueError, OSError):
        return None


BODY_HINT_RE = re.compile(r"^\s*- ([^:\[\]]+):\s*(\[|$)")   # "- Neighborhood: [neighborhood, city]", or nothing after the colon


FREE_WEIGHTS = ("dumbbells", "kettlebell")   # what a home kit lists weights for (a gym's are too many to list)
PROSE_NAME = re.compile(r"^\s*[-*]\s*name(?: or nickname)?[^:\n]*:\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE)


def _prose_name(path):
    """A name written in the profile's prose ("- Name or nickname: Sam") rather than in its settings, or ""."""
    if not os.path.exists(path):
        return ""
    m = PROSE_NAME.search(body(read_raw(path)))
    said = re.sub(r"\s*\([^)]*\)", "", m.group(1)).strip() if m else ""   # "Sam (invented)": the aside isn't the name
    if not said or placeholder(said) or said.lower().startswith(("in the settings", "[")) or len(said.split()) > 3:
        return ""
    return said


def _check_profile(path):
    """[Issue] for the profile's four files, each pointing at the file that holds what's wrong."""
    parts = part_paths(path)
    for name, part in parts.items():   # a part in the wrong format is check()'s own issue
        if os.path.exists(part) and schema_problem(part, read_raw(part)):
            return []
    try:
        p = profile(path)
    except errors.PROBLEMS as e:
        return [Issue(path, 1, str(e.code))]
    settings = p.settings

    def at(key):
        home = SETTING_HOMES.get(key, "profile.md")
        return p.sources.get(key) or parts.get(home) or os.path.join(os.path.dirname(path), home)

    out = [Issue(lost, 0, f"{k} is also set in {os.path.basename(won)}, which wins; keep it in one place")
           for k, won, lost in p.duplicates]
    out += [Issue(p.sources[k], 0, f"{k} belongs to this computer alone: ./harmonicfitness migrate moves it to "
                                   "this-computer.toml, which is never synced or backed up", note=True)
            for k in sorted(COMPUTER_ONLY) if os.path.basename(p.sources.get(k, "")) == "settings.toml"
            and not any(d[0] == k for d in p.duplicates)]
    known = set(SETTING_HOMES) | {"schema"}
    for name, part in parts.items():   # a key the tools don't read is a typo more often than not
        if os.path.exists(part):
            for key in split(part, read_raw(part))[0]:
                if key not in known:
                    close = difflib.get_close_matches(key, sorted(known), n=1, cutoff=0.6)
                    out.append(Issue(part, 0, f"unknown setting '{key}', which no tool reads"
                                              + (f" (did you mean {close[0]}?)" if close else ""), note=True))
    out += [i._replace(path=at("render")) for i in route_issues(p)]
    refused = scalar_problems(settings)   # a single setting the tools refuse as written
    out += [Issue(at(key), 0, message, note=note) for key, message, note in refused]
    refused = {key for key, _, _ in refused}
    if "words_per_minute" not in settings:
        out.append(Issue(at("words_per_minute"), 0, "no words_per_minute (./harmonicfitness get wpm prints "
                                                    "nothing; builds use each coach's measured pace)", note=True))
    if not delivery_patterns(p):
        out.append(Issue(at("deliver_to"), 0, "no deliver_to folder, so finished MP3s stay in me/workouts/",
                         note=True))
    for key, message, note in shape_problems(settings, SHAPED):   # interests: below
        out.append(Issue(at(key), 0, message, note=note))
    seen = {}
    for i, f in enumerate(table_list(settings.get("feeds")), 1):
        kind = str(f.get("kind", "")).lower()
        name = f.get("label") or f"feed {i}"
        if kind in ("rss", "weekly") and not unfilled(f.get("value")):
            key = feed_key(f.get("value"))
            if key in seen:
                out.append(Issue(at("feeds"), 0, f"feed '{name}' is '{seen[key]}' again (the same address); only "
                                                 "the first is fetched: delete the other", note=True))
            seen.setdefault(key, name)
        if kind not in FEED_KINDS:
            out.append(Issue(at("feeds"), 0, f"feed '{name}': unknown kind '{f.get('kind', '')}' "
                                             f"(one of {', '.join(FEED_KINDS)})"))
        elif unfilled(f.get("value")) or unfilled(f.get("label")):
            out.append(Issue(at("feeds"), 0, f"feed '{name}' isn't filled in yet ({kind}: "
                                             f"{f.get('value') or 'no value'}); fill it in or remove it"))
    if not feed_sources(p):
        out.append(Issue(at("feeds"), 0, "no feeds, so research searches for everything", note=True))
    out += _interest_problems(at("interests"), settings)
    out += _topic_problems(at("skip_formats"), p, settings)
    for key in HANDLE_KEYS.values():
        for h in str_list(settings.get(key)):
            if placeholder(h):
                out.append(Issue(at(key), 0, f"{key}: '{h}' isn't filled in yet"))
    cat = _catalog()
    if experience(p) is None and "experience" not in refused:
        out.append(Issue(at("experience"), 0, "no experience level: novice, experienced or advanced", note=True))
    if listener_name(p) is None:
        said = _prose_name(parts["profile.md"])
        out.append(Issue(at("name"), 0, f"no name, though the prose says '{said}': write name = \"{said}\" in the "
                                        "settings, which is what the coach reads" if said else
                                        "no name: the coach can't greet the listener by name", note=True))
    if cat:
        for key in ("likes", "dislikes"):
            for name in _names(p, key):
                if not catalog.resolve(cat, name):
                    out.append(Issue(at(key), 0, f"{key}: '{name}' isn't a movement in the catalog", note=True))
        for kit, equipment in kits(p).items():
            for e in equipment:
                if e not in cat.equipment:
                    out.append(Issue(at("kits"), 0, f"kit '{kit}': '{e}' isn't equipment in the catalog",
                                     note=True))
    for k in table_list(settings.get("kits")):
        free = [e for e in str_list(k.get("equipment")) if e in FREE_WEIGHTS]
        if free and not kit_weight_table(k)[1]:
            out.append(Issue(at("kits"), 0, f"kit '{k.get('name', '?')}' has {' and '.join(free)} but no weights, so "
                                            "scripts name each load by effort; add the weights you have, such as "
                                            f"weights = {{ {free[0]} = [10, 15] }} and unit = \"lb\"", note=True))
        for problem in kit_problems(k):
            out.append(Issue(at("kits"), 0, f"kit '{k.get('name', '?')}': {problem}"))
    for name, part in parts.items():
        if name.endswith(".md") and os.path.exists(part):
            out += _hint_issues(part, read_raw(part))
    if setup_stage(p) == "quick":   # the quick start leaves these for later: worth knowing, nothing breaks
        out = [i._replace(note=True) if "isn't filled in yet" in i.message else i for i in out]
        out.append(Issue(at("setup"), 0, "setup's second half is still to do (interests, feeds, delivery, your "
                                         "own coach): say \"finish setting me up\"", note=True))
    return out


def _hint_issues(path, text):
    """[Issue] for each `- Label: [hint]` or `- Label:` line in a file's prose: still the template's, or empty.
    A block that won't parse is reported elsewhere; it has no prose to scan."""
    try:
        rest = body(text)
    except errors.PROBLEMS:
        return []
    offset = len(text.splitlines()) - len(rest.splitlines())
    out = []
    for n, line in enumerate(rest.splitlines(), 1):
        m = BODY_HINT_RE.match(line)
        if m and m.group(2):   # the template's [hint], still there
            out.append(Issue(path, n + offset, f"'{m.group(1).strip()}' isn't filled in yet (still the template's "
                                               "[hint]); fill it in or delete the line"))
        elif m:                # an empty label: worth knowing, nothing breaks
            out.append(Issue(path, n + offset, f"'{m.group(1).strip()}' isn't filled in yet (empty); fill it in or "
                                               "delete the line", note=True))
    return out


def setup_stage(p):
    """"quick" while the quick start's second half is still to do (the profile's `setup` setting), else "full"."""
    return "quick" if str(p.settings.get("setup", "")).strip().lower() == "quick" else "full"


def _interest_problems(path, settings):
    """The old [[interests]] rows (before 0.35.0) still read as topics; migrate turns them into lines."""
    rows = settings.get("interests")
    if rows is None:
        return []
    return [Issue(path, 0, "[[interests]] is the old form of the topics (still read): ./harmonicfitness migrate "
                           "turns its rows into lines under ## Topics", note=True)]


def _topic_problems(path, p, settings):
    import content   # here, not at the top: content loads the formats, which only this check needs
    r = content.recipe()
    out = []
    for name in str_list(settings.get("skip_formats")):
        if not content.format_id(r, name):
            out.append(Issue(path, 0, f"skip_formats: '{name}' isn't a format (one of {', '.join(r.formats)})"))
    for _, line in section(p.body, "Topics"):
        text = line.strip()[2:].strip() if line.strip().startswith(("- ", "* ")) else ""
        if text.startswith("[") and text.endswith("]"):
            out.append(Issue(path, 0, f"topic '{text}' isn't filled in yet (still the template's [hint]); "
                                      "write a topic of your own or delete the line"))
    if not topics(p):
        out.append(Issue(path, 0, "no topics under ## Topics, so the stories between sets are picked "
                                              "broadly (say \"update my interests\" to add some)", note=True))
    return out


def _check_health(path, text):
    try:
        settings, rest = front(text)
    except errors.PROBLEMS as e:
        return [Issue(path, 1, str(e.code))]
    h = Health(settings, rest, path)
    cat = _catalog()
    out = []
    rows = settings.get("limits") or []
    if not isinstance(rows, list):
        return [Issue(path, 0, "limits must be written as [[limits]] tables")]
    if not cat:
        return out
    good, problems = limit_rows(h, cat.areas, cat.flags)
    out += [Issue(path, 0, f"[[limits]] {problem}; the row is ignored, and the brief won't plan until it's fixed")
            for problem in problems]
    for i, row in enumerate(rows, 1):
        lim, _ = _limit_row(row, cat.areas, cat.flags)
        for mid in lim.rehab if lim else []:
            m = cat.movements.get(mid)
            if m is None or m.draft:
                out.append(Issue(path, 0, f"[[limits]] row {i}: rehab '{mid}' isn't a movement "
                                          "in the catalog (or is still a draft)", note=True))
            elif not m.rehab:
                out.append(Issue(path, 0, f"[[limits]] row {i}: rehab '{mid}' isn't a rehab movement, "
                                          "so naming it lets nothing through; name only rehab "
                                          "movements, or loosen the limit itself"))
    for word in clinician_avoids(h):
        try:
            catalog.avoid_set(cat, [word])
        except ValueError as e:
            out.append(Issue(path, 0, f"Avoid: {e}; the brief won't plan until it's fixed"))
    gap = prose_injury_gap(h, len(good) + len(cleared_rows(h, cat.areas, cat.flags)))
    if gap:
        out.append(Issue(path, 0, gap))
    return out


def health_issues(text):
    """What's wrong in a health.md's text, notes left out: while anything is, some injury may have no limit applied."""
    return [i.message for i in _check_health("health.md", text) if not i.note]


def check(home_files=None):
    """[Issue] across the context files: schema, the formats the tools read, and
    template lines not filled in yet. Issues with note=True don't stop anything."""
    out = []
    quick_by_folder = {}

    def quick(path):
        """Whether the profile beside `path` is still in the quick start (its unfilled lines are notes)."""
        folder = os.path.dirname(path)
        if folder not in quick_by_folder:
            prof = os.path.join(folder, "profile.md")
            try:
                quick_by_folder[folder] = os.path.exists(prof) and setup_stage(profile(prof)) == "quick"
            except errors.PROBLEMS:
                quick_by_folder[folder] = False
        return quick_by_folder[folder]

    for path in home_files or context_files():
        name = os.path.basename(path)
        if not os.path.exists(path):
            prof = os.path.join(os.path.dirname(path), "profile.md")
            if name in PROFILE_PARTS[1:] and os.path.exists(prof) and schema_of(read_raw(prof)) < SCHEMA:
                continue   # a profile from before 0.12.0, not split: its schema issue says what to do
            out.append(Issue(path, 0, "missing; ./harmonicfitness setup copies it from me.example/"))
            continue
        with open(path, encoding="utf-8") as f:
            text = f.read()
        problem = schema_problem(path, text)
        if problem:
            out.append(Issue(path, 0, problem))
            continue
        if name == "profile.md":
            out += _check_profile(path)
        elif name == "health.md":
            found = _check_health(path, text) + _hint_issues(path, text)
            if quick(path):   # the quick start leaves these for later: worth knowing, nothing breaks
                found = [i._replace(note=True) if "isn't filled in yet" in i.message else i for i in found]
            out += found
        elif name == "log.md":
            rest = body(text)
            offset = len(text.splitlines()) - len(rest.splitlines())
            if heading_index(rest.splitlines(), "Sessions") is None:
                out.append(Issue(path, 0, "no '## Sessions' heading"))
            for n, line in section(rest, "Sessions"):
                if line.startswith("- "):
                    s = parse_session(line, n)
                    if not isinstance(s, Session):
                        out.append(Issue(path, n + offset, s))
    if home_files is None:
        out += check_coaches()
        out += check_movements()
        old = os.path.join(paths.HOME, "exercise-science.md")
        if os.path.exists(old):   # 0.5.1 stopped reading it
            out.append(Issue(old, 0, "no longer used (sessions draw no exercise-science asides now); "
                                     "delete it once anything worth keeping is copied out", note=True))
    return out


def check_coaches(folder=None):
    """[Issue] for the coaches in me/coaches/ (not the archive or auditions): a persona.md the tools can't read,
    a local coach of the listener's own (no longer rendered), a web coach with no voice (a note while one is
    pending), a coach named as a stock coach is (which hides that coach's name), and how-they-talk lines still
    showing the template's [hint]."""
    import personas
    folder = folder or paths.PERSONAS
    found = personas.persona_dirs(folder)
    if not found:
        return []   # the eight shipped coaches are always there to choose from
    out = []
    stock = {} if folder != paths.PERSONAS else {p.name.lower(): p for p in personas.load_all(paths.SHIPPED)}
    for slug in found:
        path = os.path.join(folder, slug, "persona.md")
        try:
            p = persona(path)
        except errors.PROBLEMS as e:
            out.append(Issue(path, 0, str(e.code)))
            continue
        if isinstance(p.settings.get("aliases"), str):
            out.append(Issue(path, 0, f'aliases is one name; write it as a list, aliases = ["{p.settings["aliases"]}"] '
                                      "(read as one for now)", note=True))
        kind = p.settings.get("kind") or "local"
        kind = kind.strip().casefold() if isinstance(kind, str) else kind
        if kind not in ("local", "web"):
            out.append(Issue(path, 0, f"kind = {p.settings.get('kind')!r} isn't a kind of coach: write \"web\" (a "
                                      "voice a service designed) or \"local\""))
            continue
        if kind == "web":
            name = p.settings.get("name") or slug
            if p.settings.get("pending"):
                how = ("made the first time a build uses it" if p.settings.get("placeholder")
                       else "the coach skill auditions one")
                out.append(Issue(path, 0, f"{name} has no voice yet ({p.settings['pending']} pending): {how}",
                                 note=True))
            elif not p.settings.get("voice_id"):
                out.append(Issue(path, 0, f"{name} is a web coach with no voice_id: audition a voice and keep one "
                                          "(the coach skill)"))
            if p.settings.get("style"):
                out.append(Issue(path, 0, f"{name}: Gemini's API takes no style setting yet (2026-10-25); "
                                          "leave style empty"))
        else:
            out.append(Issue(path, 0, f"{p.settings.get('name') or slug} is a local coach of your own, which "
                                      "harmonicfitness 0.15.0 no longer renders: ./harmonicfitness migrate archives it (the ten "
                                      "shipped coaches and web coaches remain)"))
        taken = stock.get(str(p.settings.get("name") or "").strip().lower())
        if taken is not None and not taken.placeholder:   # a stock web coach's made copy is meant to win
            also = f" (its old names, {', '.join(taken.aliases)}, still find it)" if taken.aliases else ""
            out.append(Issue(path, 0, f"{taken.name} is also a coach HarmonicFitness ships: yours hides it by that "
                                      f"name{also}; rename yours to choose both", note=True))
        if p.settings.get("placeholder"):
            out.append(Issue(path, 0, f"{p.settings.get('name') or slug} is a stand-in coach: say \"I want a new "
                                      "coach\" to make your own", note=True))
        offset = len(read_raw(path).splitlines()) - len(p.body.splitlines())
        for n, line in enumerate(p.body.splitlines(), 1):
            m = BODY_HINT_RE.match(line)
            if m:
                out.append(Issue(path, n + offset, f"'{m.group(1).strip()}' still shows the template's hint"))
    return out


def check_movements(path=None):
    """[Issue] for the listener's private movements file (`movements.toml` in the context folder):
    each catalog problem that names one of its entries. None when there is no such file."""
    path = path or paths.MY_MOVEMENTS
    if not os.path.exists(path):
        return []
    try:
        extra = catalog.private_movements(path)
    except (tomllib.TOMLDecodeError, OSError) as e:
        return [Issue(path, 0, f"can't be read: {e}")]
    ids = {str(m.get("id", "")) for m in extra if isinstance(m, dict)}
    cat = catalog.load(paths.MOVEMENTS, extra=extra)
    left_out = [Issue(path, 0, f + " (left out until fixed)") for f in cat.private_faults]
    return left_out + [Issue(path, 0, p) for p in catalog.problems(cat)[len(cat.private_faults):]
                       if any(re.search(rf"\b{re.escape(i)}\b", p) for i in ids if i)]


def describe(issue):
    where = f"{show(issue.path)}{f':{issue.line}' if issue.line else ''}"
    return f"{where}: {'note: ' if issue.note else ''}{issue.message}"


def main(argv=None):
    ap = cli.ArgumentParser(prog="harmonicfitness check",
                            description="Check every context file in me/: its format, and what's still to fill in.")
    ap.parse_args(argv)
    issues = check()
    for issue in issues:
        print(describe(issue))
    problems = [i for i in issues if not i.note]
    if not problems:
        print(f"Context folder {show(paths.HOME)}: schema {SCHEMA}, every file reads as the tools expect.")
    return cli.ISSUES if problems else cli.OK


if __name__ == "__main__":
    sys.exit(cli.run(main))
