"""A draft, a brief and a menu as text, taken apart for whoever plans or writes a workout: the web app's models and an
assistant on a computer read the same pages (planning.py, hosting.py). Pure text: no files, no model."""
import re

PLACE = re.compile(r"[ \t]*\[story\]\s*\[/story\]", re.IGNORECASE)   # a skeleton's mark for a piece told during the work
SEGMENT = re.compile(r"^@@\s*(\d+)\s*\|\s*(.*?)\s*$")


def sections(text: str) -> dict[str, str]:
    """A Markdown file's `## ` sections, by heading."""
    out = {}
    for part in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        head, _, body = part.partition("\n")
        out[head.strip()] = body.strip()
    return out


def split(text: str) -> tuple[list[str], list[tuple[str, str, int, list[str]]]]:
    """A draft as (its lines before the first segment, its segments as (the @@ line, label, seconds, body lines))."""
    head, segs = [], []
    for line in text.split("\n"):
        m = SEGMENT.match(line)
        if m:
            segs.append((line, m.group(2), int(m.group(1)), []))
        elif segs:
            segs[-1][3].append(line)
        else:
            head.append(line)
    return head, segs


def coach_brief(brief: str, ids: list[str]) -> str:
    """The brief as the trainer needs it: all but the safe menu, whose entries it keeps only for the plan's
    movements, and only the Counts and Voice lines of Writing it."""
    parts, menu = [], ""
    for head, body in sections(brief).items():
        if head == "Safe menu":
            body = menu_entries(body, ids)
            menu = " ".join(ln.split("; ")[1] for ln in body.split("\n") if ln.startswith("- **") and ln.count("; ") > 1).lower()
        elif head == "Equipment notes":   # the kit's own note, and those for equipment the plan uses
            notes = [p for p in re.split(r"\n(?=\*\*)", body) if p.strip()]
            body = "\n".join(p for i, p in enumerate(notes) if i == 0 or any(
                w.rstrip("s") in menu for w in re.findall(r"[a-z]{4,}", p.split("**")[1].lower() if "**" in p else "")))
        elif head == "Writing it":
            body = "\n".join(ln for ln in body.split("\n") if ln.startswith(("- Counts:", "- Voice:")))
        parts.append(f"## {head}\n{body}")
    return brief.split("\n## ", 1)[0].strip() + "\n\n" + "\n\n".join(parts)


def plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()

# a movement's line, whatever the brief tags it with after its id ("liked", "in the last session"): read without the tags,
# a repeated movement reached the writers with no notes, no side and no limit
MENU_ENTRY = re.compile(r"^- \*\*(.+?)\*\* \(`([^`]+)`(?:, [^)]*)?\)")


def menu_entries(menu: str, ids: list[str]) -> str:
    """The safe menu's entries for the plan's movements, each named on the movements: line by its id or its name
    ("wall-slide" or "wall slide": the agent writes either, and the build reads both)."""
    keep, group, entry, side_note = [], "", [], ""
    lines = menu.split("\n")
    wanted = {plain(i) for i in ids}

    def flush():
        m = MENU_ENTRY.match(entry[0]) if entry else None
        if m and (plain(m.group(1)) in wanted or plain(m.group(2)) in wanted):
            keep.extend(entry)
    for i, ln in enumerate(lines):
        if ln.startswith("### "):
            flush()
            entry = []
            group = ln[4:].strip()
            if group == "Healthy side only" and i + 1 < len(lines) and not lines[i + 1].startswith("- "):
                side_note = lines[i + 1]
        elif ln.startswith("- **"):
            flush()
            entry = [ln + (" (healthy side only)" if group == "Healthy side only" else "")]
        elif ln.startswith("  ") and entry:
            entry.append(ln)
        elif "LIGHT ONLY" in ln and not entry:
            keep.insert(0, ln)
    flush()
    return "\n".join(keep + ([side_note] if side_note and any("healthy side only" in k for k in keep) else []))

ABOUT_HEAD = re.compile(r"^  (\S[^\n]*?) \([^)\n]*\):$", re.MULTILINE)


def section(sheet: str, start: str) -> str:
    m = re.search(rf"^## {re.escape(start)}.*?(?=^## |\Z)", sheet, re.MULTILINE | re.DOTALL)
    return m.group(0).strip() if m else ""


def never_lines(content: str) -> list[str]:
    """The listener's Never bring up lines (content.md's text), template hints and "nothing" left out, as interests.never
    reads them."""
    said = (ln.strip().lstrip("-* ").strip() for ln in section(content, "Never bring up").split("\n")[1:])
    return [f"- {x}" for x in said if x and not x.startswith("[") and x.casefold() not in ("nothing", "none")]


def never_said(content: str) -> str:
    """Those lines as a section for whoever speaks: the host is handed the date and the weather beside them, and named the
    weekday to a listener whose list rules it out (2026-11-22). "" when there are none."""
    lines = never_lines(content)
    return ("# Never bring up\n\nThe listener's own list: none of it is said anywhere in the script, in a story or "
            "a line of coaching, whatever the notes, the time or the weather here give.\n" + "\n".join(lines) + "\n\n") if lines else ""
