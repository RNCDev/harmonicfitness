"""The movement catalog (format 3): one TOML file of equipment, kit presets, the fixed lists of
movement patterns, muscles, joint areas and flags, and every movement with its loads and timing.

`load` reads knowledge/movements.toml (plus any private movements) and `problems` checks it, one
plain sentence per fault. `limit_cues` gives the spoken lines a coach says while a limit is active. `resolve` turns a name from the log or a script into a movement. An entry
is a draft until it carries every field; drafts are checked lightly and never planned from.
`select` picks the movements a kit, level and the listener's limits allow.
Library only; the command line lives elsewhere.
"""
import os
import re
import tomllib
from dataclasses import dataclass, field
from typing import Dict, List, NamedTuple, Optional, Set, Tuple

import paths

POSITIONS = ("standing", "seated", "lying", "side-lying", "kneeling", "all-fours")
MEASURES = ("reps", "time")
LEVELS = ("novice", "experienced", "advanced")
# each level as the listener picks it at setup, and how much the coach explains to them (the brief's Level line)
LEVEL_SAID = {
    "novice": "I'm new to this, or it's been a long while.",
    "experienced": "I've trained before and know the basic moves, but I'm no expert.",
    "advanced": "I know my way around and want to be pushed.",
}
LEVEL_EXPLAINING = {
    "novice": "walk them through every setup, step by step in plain words, and say what a gym term means the first time, unless their background or their feedback says they know it",
    "experienced": "the whole setup the first time a movement appears, then the target and one point a set",
    "advanced": "name the movement and give the one cue that matters; no lesson, even the first time",
}
INTENSITIES = ("strength", "conditioning", "mobility", "skill", "breathing")
EFFORTS = ("easy", "moderate", "hard")   # how hard a conditioning entry is; every one carries it
FORMAT = 4   # 4 (0.118.0): `limits`, the stored safety answers, `kinds` and `main`
# Flags a limit rules out by default, by area and level, on top of the row's own flags: an off-limits
# low back keeps out bending and twisting the spine (injury-playbook.md, Low back).
AREA_FLAGS = {("low-back", "off-limits"): ("spine-flexion", "spine-twist"),
              ("rib", "off-limits"): ("spine-twist", "lying-side", "hanging")}
# Patterns a limit rules out by default, whatever the catalog rates the area: an off-limits rib has no pushing, pulling,
# twisting or carrying (limits.toml). 184 movements were offered under one until 0.124.1, never rated for the rib.
AREA_PATTERNS = {("rib", "off-limits"): ("horizontal-push", "vertical-push", "horizontal-pull", "vertical-pull",
                                         "rotation", "carry")}
# Positions a limit rules out by default: an off-limits ankle or foot keeps out anything done
# standing, which puts weight through both feet whatever the catalog rates the ankle, and anything
# kneeling or on all fours, where the top of the foot rests on the floor with the ankle pointed (the
# ankle's limit cue keeps it relaxed, never pointed).
AREA_POSITIONS = {("ankle", "off-limits"): ("standing", "kneeling", "all-fours"),
                  ("foot", "off-limits"): ("standing", "kneeling", "all-fours")}
# Equipment that loads a movement; a movement needing none of it is bodyweight (a chair, bench, towel
# or mat only holds or supports the body).
LOAD_EQUIPMENT = ("dumbbells", "kettlebell", "band", "mini-band", "cable", "machines", "barbell", "smith-machine",
                  "trap-bar", "sled", "medicine-ball", "slam-ball", "ankle-weights", "weight-vest")
LOAD_MAX = 3
# Areas that work as one chain: fast work that loads any of them counts as loading each, so a fast
# pedal stroke rated only on the ankle and foot still stays out under a delicate calf.
CHAINS = (("foot", "ankle", "calf"),)
SIDE_WORDS = ("left ", "right ", "both sides ")
LIMIT_SIDES = ("left", "right", "both")
LIMIT_LEVELS = ("off-limits", "delicate")
YES, HEALTHY, NO = "yes", "healthy-side", "no"   # a stored safety answer, from the loosest to the strictest
ANSWERS = (YES, HEALTHY, NO)
MAIN_FOR = ("strength", "conditioning")          # the sessions a movement can be a main one in (`main`)
SPOKEN_OK = re.compile(r"[A-Za-z .,'?!-]*")
SIDE_SLOT = "{side}"   # in a limit cue: the limit's side, or BOTH_SIDES' word for its level
BOTH_SIDES = {"off-limits": "injured", "delicate": "sore"}
CUES_MOST = 3          # lines a limit cue table holds per area and level, at most


@dataclass
class Movement:
    id: str
    name: str
    aliases: List[str]
    needs: List[str]
    position: str
    sided: bool
    measure: str
    patterns: List[str]
    muscles: List[str]
    loads: Dict[str, int]
    support: Dict[str, int]
    flags: List[str]
    intensity: str
    level: str
    seconds_per_rep: int
    hold_seconds: int
    transition_seconds: int
    rehab: bool
    draft: bool
    setup: str
    cues: List[str]
    easier: List[str]
    harder: List[str]
    private: bool = False
    effort: str = ""         # easy, moderate or hard, on conditioning entries
    has_loads: bool = True   # False when the entry has no `loads` key at all (an empty table is fine)
    rep: str = ""            # spoken: what one rep is, or what a timed hold is and what ends it
    feel: str = ""           # spoken: where it should be felt, and where not (the check without a mirror)
    faults: List[str] = field(default_factory=list)   # spoken: common mistakes, each with its fix
    limits: Dict[str, object] = field(default_factory=dict)   # area -> its answer, or {level: answer} (answer())
    kinds: List[str] = field(default_factory=list)    # what a listener calls it: "no squats" means every squat
    main: List[str] = field(default_factory=list)     # the sessions (MAIN_FOR) it can be a main movement in


@dataclass
class Catalog:
    format: int
    patterns: List[str]
    muscles: List[str]
    areas: List[str]
    flags: List[str]
    equipment: Dict[str, dict]
    presets: Dict[str, List[str]]
    movements: Dict[str, Movement]
    entries: List[Movement] = field(default_factory=list)   # every entry in order, repeats included
    limit_cues: Dict[str, Dict[str, List[str]]] = field(default_factory=dict)   # area -> level -> spoken lines
    private_faults: List[str] = field(default_factory=list)   # private entries left out, and why
    unlisted: Tuple[str, ...] = ()   # real movements the catalog doesn't hold ([unlisted]): never on a menu
    preset_avoid: Dict[str, List[str]] = field(default_factory=dict)   # preset -> flags or ids it rules out
    kinds: Dict[str, List[str]] = field(default_factory=dict)   # kind -> the words a listener says for all of it


LIST_FIELDS = ("aliases", "needs", "patterns", "muscles", "flags", "cues", "easier", "harder", "faults", "kinds", "main")
TABLE_FIELDS = ("loads", "support", "limits")
INT_FIELDS = ("seconds_per_rep", "hold_seconds", "transition_seconds")


def _shape_faults(raw) -> List[str]:
    """What keeps a private [[movement]] table from being read at all (the shipped catalog is held to this by
    its tests): not a table, no id, a list or table field of the wrong type, a count that isn't a number."""
    if not isinstance(raw, dict):
        return [f"an entry in {paths.show(paths.MY_MOVEMENTS)} isn't a table ([[movement]] with key = value lines)"]
    mid = raw.get("id")
    if not isinstance(mid, str) or not mid.strip():
        return [f"a movement in {paths.show(paths.MY_MOVEMENTS)} has no id"
                + (f" (named {raw['name']!r})" if isinstance(raw.get("name"), str) else "")]
    out = []
    for key in LIST_FIELDS:
        if key in raw and not (isinstance(raw[key], list) and all(isinstance(x, str) for x in raw[key])):
            out.append(f"Movement {mid}: {key} must be a list of text, such as [\"...\"]")
    for key in TABLE_FIELDS:
        if key in raw and not isinstance(raw[key], dict):
            out.append(f"Movement {mid}: {key} must be a table, such as {{ knee = 2 }}")
    for key in INT_FIELDS:
        if key in raw and (isinstance(raw[key], bool) or not isinstance(raw[key], (int, float))):
            out.append(f"Movement {mid}: {key} must be a number")
    return out


def _movement(raw: dict, private: bool) -> Movement:
    return Movement(
        id=raw["id"], name=raw.get("name", raw["id"]), aliases=list(raw.get("aliases", [])),
        needs=list(raw.get("needs", [])), position=raw.get("position", ""),
        sided=bool(raw.get("sided", False)), measure=raw.get("measure", ""),
        patterns=list(raw.get("patterns", [])), muscles=list(raw.get("muscles", [])),
        loads=dict(raw.get("loads", {})), support=dict(raw.get("support", {})),
        flags=list(raw.get("flags", [])), intensity=raw.get("intensity", ""), level=raw.get("level", ""),
        seconds_per_rep=int(raw.get("seconds_per_rep", 0)), hold_seconds=int(raw.get("hold_seconds", 0)),
        transition_seconds=int(raw.get("transition_seconds", 0)), rehab=bool(raw.get("rehab", False)),
        draft=bool(raw.get("draft", False)) or "patterns" not in raw,
        setup=raw.get("setup", ""), cues=list(raw.get("cues", [])),
        easier=list(raw.get("easier", [])), harder=list(raw.get("harder", [])), private=private,
        has_loads="loads" in raw, effort=raw.get("effort", ""), rep=raw.get("rep", ""),
        feel=raw.get("feel", ""), faults=list(raw.get("faults", [])), limits=_answers(raw.get("limits", {})),
        kinds=list(raw.get("kinds", [])), main=list(raw.get("main", [])))


def _answers(table: dict) -> Dict[str, object]:
    """`limits` as an area's answer each: its `fine` list is a yes at both levels."""
    out = {k: v for k, v in table.items() if k != "fine"}
    for area in table.get("fine", []):
        out[area] = f"{YES} and {out[area]}" if area in out else YES   # listed twice: no answer, so problems names it
    return out


def private_movements(path: Optional[str] = None) -> List[dict]:
    """The listener's private [[movement]] tables (default: `movements.toml` in the context folder),
    or none when the file is missing."""
    path = path or paths.MY_MOVEMENTS
    if not os.path.exists(path):
        return []
    with open(path, "rb") as f:
        found = tomllib.load(f).get("movement", [])
    return [found] if isinstance(found, dict) else list(found) if isinstance(found, list) else [found]


def load(path: Optional[str] = None, extra: Optional[List[dict]] = None) -> Catalog:
    """Read the catalog at `path` (default: the shipped one) plus private movement tables: `extra`,
    or, when neither is given, the listener's `movements.toml` (see `private_movements`), where an
    entry with any fault is held back as a draft and an unreadable file is skipped, named in private_faults
    (as a faulty entry is), which problems() and ./harmonicfitness check report.
    A shipped id wins over a private one with the same id."""
    auto = path is None and extra is None
    private_faults = []
    if auto:
        try:
            extra = private_movements()
        except (tomllib.TOMLDecodeError, OSError) as e:   # ./harmonicfitness check says what is wrong with it
            private_faults.append(f"{paths.show(paths.MY_MOVEMENTS)} can't be read ({e}), so all its movements "
                                  "are out (run ./harmonicfitness check)")
            extra = []
    with open(path or paths.MOVEMENTS, "rb") as f:
        data = tomllib.load(f)
    entries = [_movement(m, False) for m in data.get("movement", [])]
    unlisted = _unlisted(data.get("unlisted", {}), entries)
    for raw in extra or []:   # one bad private entry is left out and named, never a crash for every command
        faults = _shape_faults(raw)
        if faults:
            private_faults += faults
        else:
            entries.append(_movement(raw, True))
    movements: Dict[str, Movement] = {}
    for m in entries:
        movements.setdefault(m.id, m)
    cat = Catalog(
        format=data.get("format", 0), patterns=list(data.get("patterns", [])), muscles=list(data.get("muscles", [])),
        areas=list(data.get("areas", [])), flags=list(data.get("flags", [])),
        equipment=dict(data.get("equipment", {})),
        presets={k: list(v.get("equipment", [])) for k, v in data.get("presets", {}).items()},
        movements=movements, entries=entries,
        limit_cues=dict(data.get("limit_cues", {})), private_faults=private_faults, unlisted=unlisted,
        preset_avoid={k: list(v.get("avoid", [])) for k, v in data.get("presets", {}).items() if v.get("avoid")},
        kinds={k: list(v) for k, v in data.get("kinds", {}).items()})
    if auto:   # an explicit `extra` is being checked, so its faults stay visible
        _hold_back_faulty_private(cat)
    return cat


def _unlisted(table, shipped: List[Movement]) -> Tuple[str, ...]:
    """The [unlisted] names: real movements the catalog doesn't hold ("pistol squat"), which the menu scan
    refuses as never on a menu. ValueError when the table isn't `names = [strings]`, or a name (or its
    plural or singular) is also a shipped movement's id, name or alias: an alias would point at a different
    movement, and a name in both would be refused and allowed at once. Only the shipped entries are
    compared, so a listener's private movement of that name never stops a command (the scan lets it win)."""
    names = table.get("names", []) if isinstance(table, dict) else None
    if not isinstance(names, list) or not all(isinstance(n, str) and n.strip() for n in names):
        raise ValueError("[unlisted] names must be a list of movement names")
    known = {plain(n) for m in shipped for n in [m.id, m.name] + list(m.aliases)}
    for name in names:
        key = plain(name)
        forms = {key, key[:-1] if key.endswith("s") else key, key[:-2] if key.endswith("es") else key}
        if forms & known or {f + "s" for f in forms} & known:
            raise ValueError(f"[unlisted] name \"{name}\" is also a movement in the catalog; take it out of [unlisted]")
    return tuple(names)


_default: Optional[tuple] = None   # (the files' state, the catalog loaded from them)


def _stamp(path):
    try:
        st = os.stat(path)
        return path, st.st_mtime_ns, st.st_size
    except OSError:
        return path, None, None


def default() -> Catalog:
    """The shipped catalog plus the listener's private movements, as load() reads them, loaded once per process
    and again only when either file changes. For reading: the log, the brief and check resolve names through
    it many times in one command. Don't change what it returns."""
    global _default
    stamp = (_stamp(paths.MOVEMENTS), _stamp(paths.MY_MOVEMENTS))
    if _default is None or _default[0] != stamp:
        _default = (stamp, load())
    return _default[1]


def _hold_back_faulty_private(cat: Catalog) -> None:
    """A private entry with any fault (a missing load table, an unknown level) is planned as a draft,
    never with guessed values; `./harmonicfitness check` names the fault."""
    private = [m for m in cat.entries if m.private and not m.draft]
    if not private:
        return
    faults = problems(cat)
    for m in private:
        if any(re.search(rf"\b{re.escape(m.id)}\b", p) for p in faults):
            m.draft = True


def spoken_fault(text: str) -> Optional[str]:
    """What is wrong with a piece of spoken text, or None."""
    if any(c.isdigit() for c in text):
        return "a digit"
    if not SPOKEN_OK.fullmatch(text):
        return "a symbol or bracket"
    return None


def loaded(m: Movement) -> bool:
    """True when the movement needs load equipment (dumbbells, a cable and the like), not just a body."""
    return any(alt in LOAD_EQUIPMENT for need in m.needs for alt in need.split("|"))


def problems(cat: Catalog) -> List[str]:
    out: List[str] = [f + " (left out until fixed)" for f in cat.private_faults]
    if cat.format != FORMAT:
        out.append(f"The catalog has format {cat.format}; this version reads format {FORMAT}.")
    seen: Dict[str, int] = {}   # lowercase id, name or alias -> index of the entry that holds it
    ids = set(cat.movements)
    entries = cat.entries or list(cat.movements.values())
    for n, m in enumerate(entries):
        for label, word in [("id", m.id), ("name", m.name)] + [("alias", a) for a in m.aliases]:
            key = word.lower()
            if seen.setdefault(key, n) != n:
                out.append(f"The {label} \"{word}\" on movement {m.id} is already used by movement {entries[seen[key]].id}.")
        if not m.patterns:
            out.append(f"Movement {m.id} has no patterns; every entry, draft or not, needs at least one.")
        for p in m.patterns:
            if p not in cat.patterns:
                out.append(f"Movement {m.id} has the unknown pattern \"{p}\".")
        for mu in m.muscles:
            if mu not in cat.muscles:
                out.append(f"Movement {m.id} has the unknown muscle \"{mu}\".")
        for label, table in (("loads", m.loads), ("support", m.support)):
            for area, value in table.items():
                if area not in cat.areas:
                    out.append(f"Movement {m.id} has the unknown area \"{area}\" in its {label}.")
                if not isinstance(value, int) or not 0 <= value <= LOAD_MAX:
                    out.append(f"Movement {m.id} has the {label} value {value} for {area}, outside 0 to {LOAD_MAX}.")
        if m.support and not m.sided:
            out.append(f"Movement {m.id} has support but is not sided; support is the load on the resting side.")
        for f in m.flags:
            if f not in cat.flags:
                out.append(f"Movement {m.id} has the unknown flag \"{f}\".")
        if m.intensity and m.intensity not in INTENSITIES:
            out.append(f"Movement {m.id} has the unknown intensity \"{m.intensity}\".")
        if m.effort and m.effort not in EFFORTS:
            out.append(f"Movement {m.id} has the unknown effort \"{m.effort}\" (choose from: {', '.join(EFFORTS)}).")
        if m.effort and m.intensity and m.intensity != "conditioning":
            out.append(f"Movement {m.id} has an effort but is not a conditioning movement; only those carry one.")
        out += _label_problems(cat, m)
        if m.level and m.level not in LEVELS:
            out.append(f"Movement {m.id} has the unknown level \"{m.level}\".")
        if m.position not in POSITIONS:
            out.append(f"Movement {m.id} has the unknown position \"{m.position}\".")
        if m.measure not in MEASURES:
            out.append(f"Movement {m.id} has the unknown measure \"{m.measure}\".")
        if not m.draft:
            missing = []
            if not m.has_loads:
                missing.append("loads")
            if not m.muscles:
                missing.append("muscles")
            if not m.intensity:
                missing.append("intensity")
            if not m.level:
                missing.append("level")
            if m.intensity == "conditioning" and not m.effort:
                missing.append("effort")
            if m.transition_seconds <= 0:
                missing.append("transition_seconds")
            if m.measure == "reps" and m.seconds_per_rep <= 0:
                missing.append("seconds_per_rep")
            if m.measure == "time" and m.hold_seconds <= 0:
                missing.append("hold_seconds")
            if missing:
                out.append(f"Movement {m.id} is not a draft but is missing {', '.join(missing)}.")
        for need in m.needs:
            for alt in need.split("|"):
                if alt not in cat.equipment:
                    out.append(f"Movement {m.id} needs the unknown equipment \"{alt}\".")
        for label, ref in [("easier", m.easier), ("harder", m.harder)]:
            for other in ref:
                if other not in ids:
                    out.append(f"Movement {m.id} lists \"{other}\" as {label}, which is not a movement in the catalog.")
        for label, text in ([("setup", m.setup), ("rep", m.rep), ("feel", m.feel)] + [("cue", c) for c in m.cues]
                            + [("fault", f) for f in m.faults]):
            fault = spoken_fault(text)
            if fault == "a digit":
                out.append(f"The {label} of movement {m.id} has a digit in it: \"{text}\".")
            elif fault:
                out.append(f"The {label} of movement {m.id} has a symbol or bracket in it: \"{text}\".")
    out += _cue_problems(cat)
    for name, equipment in cat.presets.items():
        for item in equipment:
            if item not in cat.equipment:
                out.append(f"The preset {name} lists the unknown equipment \"{item}\".")
    for name, words in cat.preset_avoid.items():
        try:
            avoid_set(cat, words)
        except ValueError as e:
            out.append(f"The preset {name}'s avoid list has {e}.")
    return out


def _label_problems(cat: Catalog, m: Movement) -> List[str]:
    """Faults in the labels code decides from. Every area is answered at both levels, never more loosely than the
    movement's own loads and flags say (rule), nor more loosely off limits than delicate; a movement named for a kind
    ("box squat") carries it, so asking for none of them leaves it out."""
    out = [f"Movement {m.id} has the unknown kind \"{k}\"." for k in m.kinds if k not in cat.kinds]
    out += [f"Movement {m.id} has the unknown main \"{x}\" (choose from: {', '.join(MAIN_FOR)})." for x in m.main if x not in MAIN_FOR]
    if not m.private:
        words = f" {plain(m.name)} "
        out += [f"Movement {m.id} is named for the kind \"{k}\" but isn't labeled with it." for k in cat.kinds
                if f" {plain(k)} " in words and k not in m.kinds]
    if not m.limits:   # worked out by rule: every private movement, until its owner writes the answers
        return out + ([] if m.draft or m.private else [f"Movement {m.id} has no limits: every area needs its answer."])
    out += [f"Movement {m.id} has the unknown area \"{a}\" in its limits." for a in m.limits if a not in cat.areas]
    for area in cat.areas:
        stored = m.limits.get(area)
        given = [stored.get(level) if isinstance(stored, dict) else stored for level in ("delicate", "off-limits")]
        if any(a not in ANSWERS for a in given):
            out.append(f"Movement {m.id} needs an answer for {area} in its limits, delicate and off limits: {', '.join(ANSWERS)}.")
            continue
        if ANSWERS.index(given[1]) < ANSWERS.index(given[0]):
            out.append(f"Movement {m.id}: its answer for {area} is looser off limits than delicate.")
        for level, a in zip(("delicate", "off-limits"), given):
            least = rule(m, area, level)[0]
            if ANSWERS.index(a) < ANSWERS.index(least):
                out.append(f"Movement {m.id}: its answer for {area} {level} is \"{a}\", looser than its loads and flags allow (\"{least}\").")
            if a == HEALTHY and not m.sided:
                out.append(f"Movement {m.id}: {area} is \"{HEALTHY}\", but it isn't a one-sided movement.")
    return out


def _cue_problems(cat: Catalog) -> List[str]:
    """Faults in [limit_cues]: an unknown area or level, a level with no lines or too many, and spoken
    text with a digit or symbol once its side is filled in."""
    out: List[str] = []
    for area, levels in cat.limit_cues.items():
        if area not in cat.areas:
            out.append(f"The limit cues name the unknown area \"{area}\".")
        if not isinstance(levels, dict):
            out.append(f"The limit cues for {area} are not a table of levels.")
            continue
        for level, lines in levels.items():
            if level not in LIMIT_LEVELS:
                out.append(f"The limit cues for {area} name the unknown level \"{level}\" "
                           f"(choose from: {', '.join(LIMIT_LEVELS)}).")
            if not (isinstance(lines, list) and 1 <= len(lines) <= CUES_MOST and all(isinstance(x, str) for x in lines)):
                out.append(f"The limit cues for {area} {level} need one to {CUES_MOST} lines of text.")
                continue
            for line in lines:
                fault = spoken_fault(line.replace(SIDE_SLOT, "left"))
                if fault:
                    out.append(f"A limit cue for {area} {level} has {fault} in it: \"{line}\".")
    return out


def limit_cues(cat: Catalog, limit: "Limit") -> List[str]:
    """The spoken lines for one limit, its side filled in: left or right, else the level's word for
    an unsided limit ("injured" off limits, "sore" delicate). None in the catalog: no lines."""
    side = limit.side if limit.side in ("left", "right") else BOTH_SIDES.get(limit.level, "injured")
    levels = cat.limit_cues.get(limit.area)
    lines = levels.get(limit.level) if isinstance(levels, dict) else None
    return [line.replace(SIDE_SLOT, side) for line in lines if isinstance(line, str)] if isinstance(lines, list) else []


QUOTES = str.maketrans({"\u2019": "'", "\u2018": "'", "\u02bc": "'"})   # curly and modifier apostrophes


def fold(text: str) -> str:
    """Lower case with every apostrophe as ': the one folding the menu scan, the name matcher and the take
    check share, so they never disagree over "farmer’s carry"."""
    return text.lower().translate(QUOTES)


def plain(text: str, hyphens: bool = False) -> str:
    """Text as compared: lower case, letters and apostrophes only (and hyphens when `hyphens`), single
    spaces. Without hyphens, a hyphen and a space are alike."""
    keep = r"[^a-z'-]+" if hyphens else r"[^a-z']+"
    return " ".join(re.sub(keep, " ", fold(text)).split())


def resolve(cat: Catalog, name: str) -> Optional[Movement]:
    """The movement a spoken, declared or logged name means, or None: an id, a name or an alias, with a leading
    side word dropped, a plural forgiven (goblet squats, bench presses) and a hyphen or a space alike (push
    up, push-up). The one matcher: the menu check, the log and the profile's likes all resolve through it."""
    said = " ".join(name.lower().split())
    for side in SIDE_WORDS:
        if said.startswith(side):
            said = said[len(side):]
            break
    if said in cat.movements:
        return cat.movements[said]
    key = plain(said)
    forms = {key}
    if key.endswith("es"):
        forms.add(key[:-2])
    if key.endswith("s") and not key.endswith("ss"):
        forms.add(key[:-1])   # "goblet squats" means "goblet squat"
    index = _names_index(cat)
    hits = [index[f] for f in forms if f in index]
    return min(hits, key=lambda h: h[0])[1] if hits else None   # the first movement in catalog order, as a scan would find it


def key(cat: Optional[Catalog], name: str) -> str:
    """A movement's identity in the log: its catalog id, or its name lowercased when the catalog (or no
    catalog) doesn't know it."""
    found = resolve(cat, name) if cat else None
    return found.id if found else name.strip().lower()


def shown_names(cat: Catalog, words: List[str]) -> List[tuple]:
    """[(display name, [names it goes by])] for movements as declared or logged, each once, in order: what
    draft.summary and the Logs page's timeline find in a segment's label."""
    out = {}
    for word in words:
        m = cat.movements.get(word) or resolve(cat, word)
        shown = (m.name if m else word).strip()
        out.setdefault(shown[:1].upper() + shown[1:], []).extend([word] + ([m.name, m.id] + list(m.aliases) if m else []))
    return list(out.items())


def _names_index(cat: Catalog) -> Dict[str, tuple]:
    """{plain name, id or alias: (catalog position, movement)}, the first holder of each kept; built once per
    catalog (and again if its movements change)."""
    cached = cat.__dict__.get("_index")
    if cached and cached[0] == len(cat.movements):
        return cached[1]
    index: Dict[str, tuple] = {}
    for n, m in enumerate(cat.movements.values()):
        for known in [m.name, m.id] + m.aliases:
            index.setdefault(plain(known), (n, m))
    cat.__dict__["_index"] = (len(cat.movements), index)
    return index


def equipment_keys(cat: Catalog, words: List[str]) -> Set[str]:
    """Equipment keys for names given as keys or as a catalog alias; ValueError on an unknown one."""
    by_word: Dict[str, str] = {}
    for key, info in cat.equipment.items():
        by_word[key.lower()] = key
        for alias in info.get("aliases", []):
            by_word.setdefault(alias.lower(), key)
    out: Set[str] = set()
    for word in words:
        key = by_word.get(" ".join(word.lower().split()))
        if key is None:
            raise ValueError(f"unknown equipment \"{word}\" (choose from: {', '.join(cat.equipment)})")
        out.add(key)
    return out


def about(cat: Catalog, m: Movement, side: str = "", allowed: Optional[Set[str]] = None) -> List[str]:
    """A movement's spoken coaching from the catalog, as indented lines: setup, cues, what one rep is,
    where to feel it, the common faults with their fixes, and the easier and harder versions (with `allowed`,
    today's menu ids, only those on it: a version the menu check would refuse is no option to offer). `side`
    names the one side to work when only the healthy side is allowed."""
    where = m.position + (f", {side} side only" if side else ", one side at a time" if m.sided else "")
    out = [f"  {m.name} ({where}):", f"    Setup: {m.setup}", f"    Cues: {' '.join(m.cues)}"]
    if m.rep:
        out.append(f"    Rep: {m.rep}")
    if m.feel:
        out.append(f"    Feel: {m.feel}")
    if m.faults:
        out.append(f"    Faults: {' '.join(m.faults)}")
    for label, ids in (("Easier", m.easier), ("Harder", m.harder)):
        ids = [i for i in ids if allowed is None or i in allowed]
        if ids:
            out.append(f"    {label}: {', '.join(cat.movements[i].name if i in cat.movements else i for i in ids)}")
    return out


def of_kind(cat: Catalog, word: str) -> Set[str]:
    """Every movement of the kind a listener's word names ("squats", "running"), or none when it names no kind."""
    said = plain(word)
    return {m.id for k, words in cat.kinds.items() if said in {plain(k), *map(plain, words)}
            for m in cat.movements.values() if k in m.kinds}


def meant(cat: Catalog, word: str, every: bool = False) -> Set[str]:
    """The movements ruled out by a word: the one with exactly that id or name ("push-up"), else all of its kind
    ("push-ups", "squat"), else whichever goes by it. With `every`, a clinician's word, the kind comes first."""
    one, kind = resolve(cat, word), of_kind(cat, word)
    exact = one is not None and plain(word) in (plain(one.id), plain(one.name))
    if kind and (every or not exact):
        return kind | ({one.id} if one and every else set())
    return {one.id} if one else set()


def avoid_set(cat: Catalog, words: List[str], every: bool = False) -> Set[str]:
    """Movement ids and flags to rule out, from words a clinician's Avoid: line (`every`) or --avoid gives: a flag
    in any case ("Impact", "spine flexion"), or movements by id, name, alias or kind (meant: "overhead press",
    "squats"). ValueError names a word that is none of them, since an avoid that rules nothing out protects
    nothing."""
    out: Set[str] = set()
    for word in words:
        flag = plain(word, hyphens=True).replace(" ", "-")
        found = {flag} if flag in cat.flags else meant(cat, word, every)
        if not found:
            raise ValueError(f"\"{word.strip()}\" isn't a movement, a kind or a flag (kinds: {', '.join(cat.kinds)}; "
                             f"flags: {', '.join(cat.flags)}); name a movement as the catalog does, a kind or a flag")
        out |= found
    return out


def kit_equipment(cat: Catalog, kit: dict) -> Set[str]:
    """The equipment keys a kit stands for: its preset's list, its own `equipment`, or both."""
    out: Set[str] = set()
    if "preset" in kit:
        if kit["preset"] not in cat.presets:
            raise ValueError(f"unknown preset \"{kit['preset']}\" (choose from: {', '.join(sorted(cat.presets))})")
        out |= set(cat.presets[kit["preset"]])
    out |= set(kit.get("equipment", []))
    return out


class Limit(NamedTuple):
    """One standing limit from the listener's health file."""
    area: str
    side: str          # one of LIMIT_SIDES
    level: str         # one of LIMIT_LEVELS
    flags: List[str]   # flags this limit rules out
    rehab: List[str]   # movement ids the limit's rehab plan names; rehab entries among them skip its checks
    note: str


class Selection(NamedTuple):
    allowed: List[Movement]
    healthy_side_only: List[Movement]   # sided movements whose working side is the limited one
    left_out: Dict[str, List[str]]      # movement id -> reasons it is out


def meaning(area: str, level: str, side: str = "both") -> str:
    """What a limit rules out, in a plain sentence, for a limit given with no note."""
    where = f"the {side} {area}" if side in ("left", "right") else f"the {area}"
    if level == "off-limits":
        text = f"nothing that loads {where}, and no impact work"
    else:
        text = f"light loads only on {where}, no impact work or fast work that loads it"
    if AREA_PATTERNS.get((area, level)):
        text += ", and no pushing, pulling, carrying, twisting, hanging or lying on one side"
    elif AREA_FLAGS.get((area, level)):
        text += f", and no {' or '.join(f.replace('spine-', 'spine ') for f in AREA_FLAGS[(area, level)])}"
    return text + (", and nothing done standing, kneeling or on all fours" if AREA_POSITIONS.get((area, level)) else "")


def rule(m: Movement, area: str, level: str) -> Tuple[str, List[str]]:
    """(the answer a movement's loads, position and flags give for one area, why it isn't a yes). What the stored
    answers were first written from (0.118.0) and are held to (_label_problems); it decides only for a movement with
    none stored, a listener's own."""
    why = [f for f in AREA_FLAGS.get((area, level), ()) if f in m.flags]
    why += [p for p in AREA_PATTERNS.get((area, level), ()) if p in m.patterns]
    # any limit, delicate or off limits, rules out all impact work (landing jars the whole body), and fast work that
    # loads the area at all, on either side: fast arm work in a chair is fine for a delicate foot
    chain = next((c for c in CHAINS if area in c), (area,))
    touches = any(m.loads.get(a, 0) > 0 or m.support.get(a, 0) > 0 for a in chain)
    why += [f for f in ("impact", "fast") if f in m.flags and f not in why and (f == "impact" or touches)]
    if m.position in AREA_POSITIONS.get((area, level), ()):
        why.append(f"{m.position} with the {area} off limits")
    said, need = f"{area} {'off limits' if level == 'off-limits' else 'delicate'}", 1 if level == "off-limits" else 2
    if m.support.get(area, 0) >= need or (not m.sided and m.loads.get(area, 0) >= need):
        why.append(said)
    if why or m.loads.get(area, 0) < need:
        return (NO if why else YES), why
    # lying on one side, the working leg or arm may be the top one (a Copenhagen plank) or the bottom one (a side
    # plank), and the one-side check forbids the other side's name: a set-up that can't be said (lie on the right side,
    # right knee on the bench), so it isn't offered one side only (0.50.2's loop)
    return (NO, ["lying on one side"]) if "lying-side" in m.flags else (HEALTHY, [said])


def answer(m: Movement, area: str, level: str) -> str:
    """Whether someone with this area limited at this level does the movement: yes, on the healthy side only, or no.
    Read from its `limits`; an area missing there is a no, never a yes."""
    if not m.limits:
        return rule(m, area, level)[0]
    stored = m.limits.get(area)
    found = stored.get(level) if isinstance(stored, dict) else stored
    return found if found in ANSWERS else NO


def select(cat: Catalog, equipment: Set[str], level: str, limits: List[Limit],
           avoid: Set[str] = frozenset(), dislikes: Set[str] = frozenset()) -> Selection:
    """Sort every movement into allowed, healthy-side-only or left out, with the reasons.

    "draft" and "equipment" end the checks; the rest accumulate. A rehab entry named in a limit's
    `rehab` list skips that limit's checks (any other movement named there does not). Each limit's answer is
    the one stored with the movement (answer); on both sides, the healthy side only is a no. `avoid` holds
    movement ids or flags."""
    allowed: List[Movement] = []
    healthy: List[Movement] = []
    left_out: Dict[str, List[str]] = {}
    for lim in limits:
        if lim.level not in LIMIT_LEVELS:
            raise ValueError(f"unknown limit level \"{lim.level}\" (choose from: {', '.join(LIMIT_LEVELS)})")
        if lim.side not in LIMIT_SIDES:
            raise ValueError(f"unknown limit side \"{lim.side}\" (choose from: {', '.join(LIMIT_SIDES)})")
    named = {i for lim in limits for i in lim.rehab}
    for m in cat.movements.values():
        if m.draft:
            left_out[m.id] = ["draft"]
            continue
        if not all(any(alt in equipment for alt in need.split("|")) for need in m.needs):
            left_out[m.id] = ["equipment"]
            continue
        reasons: List[str] = []
        one_side: List[tuple] = []   # (limited side, reason) where only the working side is loaded
        if LEVELS.index(m.level) > LEVELS.index(level):
            reasons.append("level")
        if m.id in dislikes:
            reasons.append("disliked")
        if m.id in avoid or any(f in avoid for f in m.flags):
            reasons.append("avoided")
        if m.rehab and m.id not in named:
            reasons.append("rehab")
        for lim in limits:
            if m.rehab and m.id in lim.rehab:
                continue
            reasons += [f for f in lim.flags if f in m.flags]   # a flag the limit's own row rules out
            said = answer(m, lim.area, lim.level)
            why = f"{lim.area} {'off limits' if lim.level == 'off-limits' else 'delicate'}"
            if said == HEALTHY and lim.side != "both":
                one_side.append((lim.side, why))
            elif said != YES:
                reasons += rule(m, lim.area, lim.level)[1] or [why]
        if {side for side, _ in one_side} >= {"left", "right"}:
            reasons += [why for _, why in one_side]   # no healthy side is left to work
        if reasons:
            left_out[m.id] = list(dict.fromkeys(reasons))
        elif one_side:
            healthy.append(m)
        else:
            allowed.append(m)
    return Selection(allowed, healthy, left_out)
