"""The listener's program in Settings (`GET /api/level`, `PUT /api/level`): their level, novice, experienced or
advanced, picked by the sentence that fits them, which sets the movements, the doses and how much the coach explains;
and the most sets of any one movement in a session (`max_sets`, 1 to 3), where fewer means more movements.

Reading is in-process, from the engine's own modules (as start.py reads the files); a change runs the engine's
`set experience` in a temporary folder, as the Logs page's calls do (workouts._run), and comes back as the files it
changed, for the caller to write back. With none set the engine plans as a novice, so that's what shows."""
import tomllib

from . import enginelib
from .workouts import Refused, _ok, _run


def parts(engine_root: str) -> tuple[str, ...]:
    """The files `current` reads (the profile's four), so a caller can fetch only those."""
    ctx, = enginelib.modules(engine_root, "context")
    return tuple(ctx.PROFILE_PARTS)


def current(engine_root: str, files: dict[str, bytes]) -> dict:
    """{"level", "set", "choices": [{"level", "said"}], "max_sets", "most_sets"}: the level the engine reads (its home
    file first), else novice with "set" false; and the most sets of one movement, the engine's default when unset or
    not one it reads."""
    fm, ctx, catalog = enginelib.modules(engine_root, "frontmatter", "context", "catalog")
    found, sets = None, None
    for part in ctx.PROFILE_PARTS:   # profile.md, its home, first: the home file wins
        text = (files.get(part) or b"").decode("utf-8", errors="replace")
        if not text:
            continue
        try:
            settings = tomllib.loads(text) if part.endswith(".toml") else fm.front(text)[0]
        except Exception:   # noqa: BLE001 - a damaged file `check` reports; here it just has no level
            continue
        found = found or ctx.experience(ctx.Profile(settings, ""))
        if sets is None and "max_sets" in settings:
            try:
                sets = ctx.max_sets(ctx.Profile(settings, ""))
            except Exception:   # noqa: BLE001 - a value out of range `check` reports; here it shows the default
                pass
    return {"level": found or "novice", "set": found is not None,
            "choices": [{"level": lv, "said": catalog.LEVEL_SAID[lv]} for lv in catalog.LEVELS],
            "max_sets": sets or ctx.MOST_SETS, "most_sets": ctx.MOST_SETS}


def choose_sets(engine_root: str, files: dict[str, bytes], n: int) -> dict[str, bytes | None]:
    """The files `set max_sets <n>` changed (training.md)."""
    result, changed = _run(engine_root, files, ["set", "max_sets", str(int(n))])
    _ok(result)
    if not changed:
        raise Refused("The sets couldn't be saved.", "failed")
    return changed


def choose(engine_root: str, files: dict[str, bytes], level: str) -> dict[str, bytes | None]:
    """The files `set experience <level>` changed (profile.md)."""
    result, changed = _run(engine_root, files, ["set", "experience", level])
    _ok(result)
    if not changed:
        raise Refused("The level couldn't be saved.", "failed")
    return changed
