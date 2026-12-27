#!/usr/bin/env python3
"""The movements a kit allows, by movement pattern, for browsing the catalog.

This filter applies no health limits of its own: every movement printed fits the equipment and level and
breaks none of the movements or flags to avoid, but the limits in the health file are not checked. With --limit it
prints the catalog's stored answers for that limit instead, every movement under yes, healthy side only or no.
It is for browsing (such as finding a movement's name for likes and dislikes); a session's plan,
warm-up and cool-down included, comes from `./harmonicfitness brief`'s safe menu, which applies the limits. Read
from the movement catalog (knowledge/movements.toml).

    ./harmonicfitness movements --preset hotel-room --avoid impact
    ./harmonicfitness movements --equipment dumbbells,mat --pattern squat --level novice
    ./harmonicfitness movements --about goblet-squat,floor-press
    ./harmonicfitness movements --limit knee=delicate:left
"""
import os
import sys
from collections import Counter
from typing import List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog  # noqa: E402
import paths  # noqa: E402
import screen  # noqa: E402
import cli  # noqa: E402


def line(cat: catalog.Catalog, m: catalog.Movement) -> str:
    where = m.position + (", one side at a time" if m.sided else "")
    text = f"  {m.name} ({where}): {m.setup} Cues: {' '.join(m.cues)}"
    for label, ids in (("Easier", m.easier), ("Harder", m.harder)):
        if ids:
            text += f" {label}: {', '.join(cat.movements[i].name if i in cat.movements else i for i in ids)}"
    return text


def render(cat: catalog.Catalog, sel: catalog.Selection, only: Optional[str] = None) -> List[str]:
    """Allowed movements under their primary pattern in the catalog's order, then "Healthy side only",
    then the "Left out today" line. `only` limits the output to one pattern."""
    out: List[str] = []
    blocks = [(p, [line(cat, m) for m in sel.allowed if m.patterns[0] == p]) for p in cat.patterns]
    blocks.append(("Healthy side only", [line(cat, m) for m in sel.healthy_side_only
                                          if only is None or m.patterns[0] == only]))
    for heading, rows in blocks:
        if rows and (only is None or heading == only or heading == "Healthy side only"):
            out += [heading] + rows
    counts = Counter(r for reasons in sel.left_out.values() for r in reasons)
    why = ", ".join(f"{r}: {n}" for r, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
    out.append(f"Left out today: {len(sel.left_out)}" + (f" ({why})" if why else ""))
    return out


def answers(cat: catalog.Catalog, limits: List[catalog.Limit], equipment) -> List[str]:
    """Every movement by what the catalog answers for these limits, at any level, with why each no is one."""
    sel = catalog.select(cat, equipment, "advanced", limits)
    no = {i: why for i, why in sel.left_out.items() if not set(why) & {"draft", "equipment", "rehab"}}
    out = [f"Yes ({len(sel.allowed)}): " + ", ".join(m.name for m in sel.allowed),
           f"Healthy side only ({len(sel.healthy_side_only)}): " + ", ".join(m.name for m in sel.healthy_side_only), f"No ({len(no)}):"]
    return out + [f"  {cat.movements[i].name}: {', '.join(why)}" for i, why in no.items()]


# moved to catalog; the command still reaches them through this module
avoid_set, equipment_keys, about = catalog.avoid_set, catalog.equipment_keys, catalog.about


def default_level():
    """The listener's level (the profile's experience), or experienced with no profile or none set."""
    import context
    if os.path.exists(paths.PROFILE):
        return context.experience(context.profile()) or "experienced"
    return "experienced"


def main():
    ap = cli.ArgumentParser(prog="harmonicfitness movements", description=(
        "Browse the movements a kit allows, by pattern. This filter applies no health limits; "
        "plan sessions from ./harmonicfitness brief, which does."))
    kit = ap.add_mutually_exclusive_group()
    kit.add_argument("--preset", help="a kit preset from the catalog, such as hotel-room")
    kit.add_argument("--equipment", help="comma-separated equipment, as keys or aliases")
    ap.add_argument("--avoid", default="", help="comma-separated movements, kinds of them (squats) or flags to rule out")
    ap.add_argument("--level", default=None, help="novice, experienced or advanced (default: the profile's, else experienced)")
    ap.add_argument("--pattern", help="print only this movement pattern")
    ap.add_argument("--about", help="comma-separated movement ids or names: print their coaching notes")
    ap.add_argument("--limit", action="append", default=[], help="print the stored answers for a limit, area=level[:side], such as "
                                                                 "knee=delicate:left (repeat for more; any equipment unless a kit is named)")
    args = ap.parse_args()

    cat = catalog.load()
    if args.about:
        out = []
        for word in [w.strip() for w in args.about.split(",") if w.strip()]:
            m = cat.movements.get(word) or catalog.resolve(cat, word)
            if m is None:
                print(f"harmonicfitness movements: unknown movement \"{word}\"", file=sys.stderr)
                return cli.USAGE
            out += about(cat, m)
        print("\n".join(out))
        return cli.OK
    if not (args.preset or args.equipment or args.limit):
        print("harmonicfitness movements: name a kit with --preset or --equipment, or movements with --about",
              file=sys.stderr)
        return cli.USAGE
    try:
        if args.preset:
            equipment = catalog.kit_equipment(cat, {"preset": args.preset})
        elif not args.equipment:
            equipment = set(cat.equipment)
        else:
            equipment = equipment_keys(cat, [w.strip() for w in args.equipment.split(",") if w.strip()])
        avoid = avoid_set(cat, [w.strip() for w in args.avoid.split(",") if w.strip()])
        limits = [screen.parse_limit(x, cat) for x in args.limit]
        args.level = args.level or default_level()
        if args.level not in catalog.LEVELS:
            raise ValueError(f"unknown level \"{args.level}\" (choose from: {', '.join(catalog.LEVELS)})")
        if args.pattern and args.pattern not in cat.patterns:
            raise ValueError(f"unknown pattern \"{args.pattern}\" (choose from: {', '.join(cat.patterns)})")
    except ValueError as e:
        print(f"harmonicfitness movements: {e}", file=sys.stderr)
        return cli.USAGE
    if limits:
        print("\n".join(answers(cat, limits, equipment)))
        return cli.OK
    print("\n".join(render(cat, catalog.select(cat, equipment, args.level, [], avoid=avoid), args.pattern)))
    return cli.OK


if __name__ == "__main__":
    sys.exit(cli.run(main))
