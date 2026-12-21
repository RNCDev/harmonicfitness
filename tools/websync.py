"""Keep me/ on this computer in step with the listener's files on the web app (./harmonicfitness sync).

Signs in as the listener with HARMONIC_USERNAME and HARMONIC_PASSWORD (the environment or me/.env; HARMONIC_URL
names the app), as `pull` does, then compares three things for every file: what this computer holds now, what
the site holds now, and what both held at the last sync (me/web/sync-state.json, this computer's own record):

  - changed here only        sent to the site (a new file, an edit or a delete)
  - changed on the site only written here
  - changed in both          merged by the file's kind (tools/syncrules.py, docs/sync-design.md), from the copy
                             both last agreed on (me/web/base/): the logs line by line, nothing added on either
                             side lost; profile, training, content, settings and a coach's persona setting by
                             setting and section by section; where both changed the same thing, and for any
                             other file, the site's copy wins and this computer's is saved in
                             me/web/conflicts/<date>-<time>/. health.md is never merged: both copies are kept,
                             and no workout is planned until the listener says which limits hold
                             (--settled-health then sends this computer's). --prefer web or --prefer local
                             takes one side's whole file instead.

A workout folder this computer made, never synced, whose name the web app has for a different workout (another
draft) is renamed to the next free name (-2, -3) before it's sent.

The settings that belong to one computer live in me/this-computer.toml, which never syncs; in a settings.toml from
before 0.101.0 they're never taken from the site. The first sync has no record, so it merges with nothing to start from: every line of the logs
from both sides is kept, and nothing is deleted. Only the files the site keeps are synced: never .env, MP3s (each web coach's sample.mp3 excepted),
WAVs, the clip cache, render logs, lock files, auditions in progress, backups, git, or me/web/ itself. The
password goes to the app and nowhere else.

Then the workout MP3s, by the build that made each (an MP3 never changes, so there's nothing to merge): the
newest five across both sides (the five the site keeps) are sent where they're missing, the site's to the
workout folder whose build record names it, this computer's to the site, which plays it on its Logs page. Here,
the newest keep_mp3 stay after delivery (this-computer.toml; five once this computer syncs, 0 sends and fetches
none), and older ones are removed once a delivery folder or the site has them.

    ./harmonicfitness sync
    ./harmonicfitness sync --dry-run
    ./harmonicfitness sync --prefer web
    ./harmonicfitness sync --link     sign in with the one-time link on the clipboard (an app that uses Clerk)
    ./harmonicfitness sync --if-linked
                                      the workout's own sync, before the check-in and after logging: nothing at
                                      all on a computer that isn't linked, and never a stop (a sync that can't
                                      run says why in a line, and the workout goes on with this computer's copy)

Sync keeps to the account it first synced with (me/web/sync-state.json names it): another account is refused,
since a first sync with it would merge both folders, until --switch-account says that's meant.
"""
import base64
import contextlib
import datetime
import fnmatch
import hashlib
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import errors  # noqa: E402
import fileio  # noqa: E402
import keys  # noqa: E402
import locks  # noqa: E402
import paths  # noqa: E402
import syncrules  # noqa: E402
import webpull  # noqa: E402
import workouts  # noqa: E402

# What the site never keeps (web/webapp/folder.py's SKIP, which test_websync holds in step), and what is this
# computer's alone: auditions in progress, backups, git, me/web/ (pulls, conflicts and this record), and the backup's
# note of which GitHub remote this computer confirmed private (tools/backup.py).
SKIP = (
    ".env", ".env.*", "*.env", "*.lock", "workouts/.audio-cache/",
    "*.mp3", "*.wav", "*.log", "*.log.1", ".gitignore", ".DS_Store", ".cache/",
    "this-computer.toml",   # each computer's own settings (0.101.0)
    ".gitattributes",       # the merge rules of a repo (backup), this computer's git's own
)
LOCAL_ONLY = ("web/", "coaches/.auditions/", ".git/", ".backup-*", "*.bundle", "workouts/.logs/backup-remote.json")
# but a web coach's sample, which the site keeps for its Coaches page (web/webapp/folder.py's COACH_SAMPLE)
COACH_SAMPLE = re.compile(r"coaches/[^./][^/]*/sample\.mp3")
STATE = os.path.join("web", "sync-state.json")
BASE = os.path.join("web", "base")   # the copy of each mergeable file both sides last agreed on: what a merge starts from
BATCH = 200                 # files a request sends or asks for
BATCH_BYTES = 8_000_000     # and bytes a request sends, before base64


def skipped(rel):
    """Whether a path (relative to me/, with /) is never synced."""
    if COACH_SAMPLE.fullmatch(rel):
        return False
    parts = rel.split("/")
    for pat in SKIP + LOCAL_ONLY:
        if pat.endswith("/"):
            prefix = pat.split("/")[:-1]
            if parts[:len(prefix)] == prefix and len(parts) > len(prefix):
                return True
        elif "/" in pat:
            if fnmatch.fnmatchcase(rel, pat):
                return True
        elif fnmatch.fnmatchcase(parts[-1], pat) or fnmatch.fnmatchcase(parts[0], pat):
            return True
    return False


def sha(data):
    return hashlib.sha256(data).hexdigest()


def local_files(home):
    """{path: sha256} of every file here that syncs; links are never followed."""
    out = {}
    for base, dirs, names in os.walk(home, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not os.path.islink(os.path.join(base, d)))
        for name in sorted(names):
            full = os.path.join(base, name)
            rel = os.path.relpath(full, home).replace(os.sep, "/")
            if os.path.islink(full) or not os.path.isfile(full) or skipped(rel):
                continue
            with open(full, "rb") as f:
                out[rel] = sha(f.read())
    return out


def _read(home, rel):
    with open(os.path.join(home, *rel.split("/")), "rb") as f:
        return f.read()


def syncable(rel):
    """Whether a path the web app names may be written here: a plain relative path (no empty, `.` or `..` part, no
    backslash or NUL), not one that never syncs, read case-blind too (macOS and Windows fold case, so `.ENV` is
    `.env`)."""
    if not isinstance(rel, str) or not rel or "\\" in rel or "\x00" in rel or rel.startswith("/"):
        return False
    if any(part in ("", ".", "..") for part in rel.split("/")):
        return False
    return not skipped(rel) and not skipped(rel.lower())


def _check_named(rels):
    """Refuse the whole sync when the web app names a file it never keeps: nothing is written then."""
    bad = sorted(r for r in rels if not syncable(r))
    if bad:
        raise errors.HarmonicFitnessError("The web app named a file it never keeps, so nothing was synced: "
                                          + ", ".join(repr(r)[:80] for r in bad[:5]))


def _inside(home, rel):
    """The path under home, with every folder on the way resolved (a link can't send a write elsewhere)."""
    root = os.path.realpath(home)
    target = os.path.join(os.path.realpath(os.path.join(home, *rel.split("/")[:-1])), rel.split("/")[-1])
    if not target.startswith(root + os.sep):
        raise errors.HarmonicFitnessError(f"The web app named a file outside me/: {rel!r}")
    return target


# The context files the engine's writers change under a lock (locks.file_lock): sync takes the same one around
# replacing or removing them, so neither a sync nor a writer loses the other's change (0.76.0)
LOCKED = frozenset({"profile.md", "training.md", "content.md", "settings.toml", "health.md", "log.md"})


def _locked(home, rel):
    """The context file's lock while sync replaces it, for one of LOCKED; nothing for any other file."""
    return locks.file_lock(_inside(home, rel)) if rel in LOCKED else contextlib.nullcontext()


def load_fingerprint(home, account_key):
    """The site's fingerprint at the end of the last sync with this account, or None."""
    try:
        with open(os.path.join(home, STATE), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    ok = isinstance(data, dict) and data.get("account") == account_key and isinstance(data.get("fingerprint"), str)
    return data["fingerprint"] if ok else None


def load_state(home, account_key):
    """The last sync's record, {path: {"version", "sha"}}; empty when there is none, or it was for another
    account or app (a first sync, then)."""
    try:
        with open(os.path.join(home, STATE), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("account") != account_key or not isinstance(data.get("files"), dict):
        return {}
    return {p: e for p, e in data["files"].items()
            if isinstance(e, dict) and isinstance(e.get("version"), int) and isinstance(e.get("sha"), str)}


def last_account(home):
    """The account (username@url) this computer last synced with, or None when it never has."""
    try:
        with open(os.path.join(home, STATE), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data.get("account") if isinstance(data, dict) and isinstance(data.get("account"), str) else None


def save_state(home, account_key, state, fingerprint=None):
    fileio.atomic_write(os.path.join(home, STATE), json.dumps(
        {"account": account_key, "synced_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
         "fingerprint": fingerprint, "files": dict(sorted(state.items()))}, indent=1) + "\n")


def clashing_folders(local, remote, state):
    """{stem: a free name} for each workout folder this computer made that the web app also has under the same name
    with another draft (two computers offline on the same day, or a computer and the web app): this computer's has
    never been synced (no record of its draft), so it's a different workout, renamed before it's sent. Pure."""
    out, taken = {}, {p.split("/")[1] for p in list(local) + list(remote) if p.startswith("workouts/") and p.count("/") >= 2}
    for p in sorted(local):
        parts = p.split("/")
        if len(parts) != 3 or parts[0] != "workouts" or parts[2] != f"{parts[1]}.draft.txt":
            continue
        if p in remote and remote[p][1] != local[p] and p not in state:
            new = workouts.next_free(parts[1], taken | set(out.values()))
            out[parts[1]] = new
    return out


def _moved(rel, renamed):
    """A path's place once its workout folder is renamed (workouts.rename): the folder, and a file named for it."""
    parts = rel.split("/")
    if len(parts) >= 3 and parts[0] == "workouts" and parts[1] in renamed:
        old, new = parts[1], renamed[parts[1]]
        parts[1] = new
        if parts[-1].startswith(old + "."):
            parts[-1] = new + parts[-1][len(old):]
    return "/".join(parts)


def plan(local, remote, state, prefer=None):
    """What to do with each path, from this computer's {path: sha}, the site's {path: (version, sha)} and the
    last sync's {path: {"version", "sha"}}: {"push": [...], "pull": [...], "delete_here": [...],
    "delete_there": [...], "conflict": [...], "same": [...]}. Pure: it reads and writes nothing."""
    out = {k: [] for k in ("push", "pull", "delete_here", "delete_there", "conflict", "same")}
    for path in sorted(set(local) | set(remote) | set(state)):
        here, there, was = local.get(path), remote.get(path), state.get(path)
        there_sha = there[1] if there else None
        if here == there_sha:
            if here is not None:
                out["same"].append(path)
            continue
        changed_here = here != (was["sha"] if was else None)
        changed_there = (there[0] if there else None) != (was["version"] if was else None)
        if was is None and here is not None and there is not None:
            changed_here = changed_there = True   # a first sync: both hold it, differently
        if changed_here and not changed_there:
            out["push" if here is not None else "delete_there"].append(path)
        elif changed_there and not changed_here:
            out["pull" if there is not None else "delete_here"].append(path)
        elif prefer == "local":
            out["push" if here is not None else "delete_there"].append(path)
        elif prefer == "web":
            out["pull" if there is not None else "delete_here"].append(path)
        elif here is None or there is None:   # one side edited it, the other deleted it: keep the copy
            out["push" if here is not None else "pull"].append(path)
        else:
            out["conflict"].append(path)
    return out


class Site:
    """The web app's sync calls on a signed-in webpull.App."""

    def __init__(self, app):
        self.app = app
        self.fingerprint = None   # the site's folder as last seen (listing or write): unchanged since means nothing to do

    def _post(self, path, body):
        status, _, data = self.app._request("POST", path, body)
        if not 200 <= status < 300:
            detail = self.app._detail(data)
            raise errors.HarmonicFitnessError(f"The web app answered HTTP {status} for {path}"
                                              + (f": {detail}" if detail else "."))
        return json.loads(data)

    def listing(self, since=None):
        """{path: (version, sha256)}; None when the site's folder is unchanged since the fingerprint `since`."""
        path = "/api/sync" + (f"?since={urllib.parse.quote(since, safe='')}" if since else "")
        _, data = self.app.get(path)
        got = json.loads(data)
        self.fingerprint = got.get("fingerprint")
        if got.get("unchanged"):
            return None
        return {f["path"]: (f["version"], f["sha256"]) for f in got["files"]}

    def read(self, paths_):
        out = {}
        for i in range(0, len(paths_), BATCH):
            for f in self._post("/api/sync/read", {"paths": paths_[i:i + BATCH]})["files"]:
                out[f["path"]] = (f["version"], base64.b64decode(f["body"]))
        return out

    def audio(self):
        """(how many the site keeps, {build_id: {"id", "name", "bytes", "made_at"}}) of its workout MP3s; None from
        an app older than 0.101.0, which has no such list."""
        status, _, data = self.app._request("GET", "/api/sync/audio")
        if status in (404, 405):
            return None
        if not 200 <= status < 300:
            raise errors.HarmonicFitnessError(f"The web app answered HTTP {status} for /api/sync/audio.")
        got = json.loads(data)
        return int(got["keep"]), {a["build_id"]: a for a in got["audio"]}

    def fetch_audio(self, mid):
        """One kept MP3's bytes, or None when the site no longer keeps it."""
        status, data = self.app.get(f"/api/media/{urllib.parse.quote(str(mid), safe='')}?download=1", ok=(200, 404))
        return data if status == 200 else None

    def send_audio(self, build_id, name, made_at, data):
        """Keep an MP3 made here on the site: whether it kept it (False: older than the ones it keeps)."""
        query = urllib.parse.urlencode({"name": name[:200], "made_at": made_at})
        path = f"/api/sync/audio/{urllib.parse.quote(build_id, safe='')}?{query}"
        status, _, body = self.app._request("PUT", path, raw=data, content_type="audio/mpeg")
        if not 200 <= status < 300:
            detail = self.app._detail(body)
            raise errors.HarmonicFitnessError(f"The web app answered HTTP {status} for an MP3"
                                              + (f": {detail}" if detail else "."))
        return bool(json.loads(body).get("kept"))

    def write(self, changes):
        """[(path, base, bytes or None)] -> (written {path: version}, conflicts, refused)."""
        written, conflicts, refused = {}, [], []
        batch, size = [], 0

        def send():
            got = self._post("/api/sync/write", {"changes": batch})
            self.fingerprint = got.get("fingerprint") or self.fingerprint
            written.update(got["written"])
            conflicts.extend(got["conflicts"])
            refused.extend(got["refused"])
        for path, base, data in changes:
            item = {"path": path, "base": base, "body": None if data is None else base64.b64encode(data).decode("ascii")}
            if batch and (len(batch) >= BATCH or size + len(data or b"") > BATCH_BYTES):
                send()
                batch, size = [], 0
            batch.append(item)
            size += len(data or b"")
        if batch:
            send()
        return written, conflicts, refused


def sync(account, home=None, prefer=None, dry_run=False, site=None, now=None, link=None, keep_mp3=None,
         switch_account=False, settled_health=False):
    """Sign in (with `link`, a one-time sign-in link, else the account's username and password), sync the files,
    then the workout MP3s, sign out; what happened, as a dict of path lists (and the conflicts' folder).
    `keep_mp3`: the MP3s kept here (default the setting, context.keep_mp3). An account other than the one this
    computer last synced with is refused before anything is read or written, unless `switch_account`: a first sync
    merges both folders, and a sign-in link signs in as whoever the browser has signed in.

    A file changed on both sides is merged by its kind (syncrules): logs line by line, hand-edited files setting by
    setting and section by section, the web app's copy winning where both changed the same thing (this computer's is
    saved in me/web/conflicts/); a whole file takes the web app's, this computer's saved aside; health.md is never
    merged: both copies are kept and no workout is planned until the listener says which limits hold
    (`settled_health`, after they have, sends this computer's)."""
    home = home or paths.HOME
    username, password = account.get("HARMONIC_USERNAME"), account.get("HARMONIC_PASSWORD")
    computer = None if link else account.get("HARMONIC_COMPUTER_KEY")
    missing = [v for v, x in (("HARMONIC_USERNAME", username), ("HARMONIC_PASSWORD", password)) if not x]
    if missing and not link and not computer:
        raise errors.UsageError("This computer isn't linked to the web app: in its Settings > Account > Computers, "
                                "press Link a computer, copy the key, and run ./harmonicfitness keys paste computer. "
                                "(Or, once, ./harmonicfitness sync --link with a sign-in link from Settings > Account.)")
    url = webpull.base_url(account.get("HARMONIC_URL"))
    app = None
    if site is None:
        app = webpull.App(url, key=computer)
        if computer:   # a linked computer: its key signs every request, and says whose account it is
            status, _, me = app._request("GET", "/api/me")
            if status == 401:
                raise errors.UsageError("The web app doesn't know this computer's key (revoked, or from another "
                                        "account): link it again in Settings > Account > Computers, then "
                                        "./harmonicfitness keys paste computer --replace.")
            if not 200 <= status < 300:
                raise errors.HarmonicFitnessError(f"The web app answered HTTP {status} for /api/me.")
            username = json.loads(me).get("username") or username
        elif link:
            app.sign_in_link(link)
            _, me = app.get("/api/me")
            username = json.loads(me).get("username") or username
        else:
            app.sign_in(username, password)
        site = Site(app)
    account_key = f"{username}@{url}"
    try:
        before = last_account(home)
        if before is not None and before != account_key and not switch_account:
            raise errors.UsageError(f"This computer syncs with {before}, but this sign-in is {account_key}. Syncing "
                                    "would merge this me/ folder with that account's files. If that's what you want, "
                                    "run ./harmonicfitness sync --switch-account; otherwise sign in as "
                                    f"{before.split('@', 1)[0]}.")
        state = load_state(home, account_key)
        report_health = None
        held = syncrules.open_health_conflict(home)
        if held is not None and settled_health:   # the listener said which limits hold: this computer's copy goes up
            state[syncrules.HEALTH] = {"version": held.get("version"), "sha": ""}
            if not dry_run:
                os.remove(os.path.join(home, syncrules.HEALTH_CONFLICT))
            held = None
        local = local_files(home)
        quiet = held is None and local == {p: e["sha"] for p, e in state.items()}   # nothing changed here since
        remote = site.listing(since=load_fingerprint(home, account_key) if quiet else None)
        if remote is None:   # nor on the site: one small request, and nothing to do
            report = {k: [] for k in ("push", "pull", "delete_here", "delete_there", "conflict", "merged", "clashes",
                                      "refused", "lost", "renamed", "mp3_sent", "mp3_fetched", "mp3_removed",
                                      "mp3_unplaced", "mp3_too_old")}
            report.update(same=sorted(local), conflict_folder=None, health_conflict=None)
            if not dry_run:
                save_state(home, account_key, state, getattr(site, "fingerprint", None))
            return report
        _check_named(remote)
        renamed = clashing_folders(local, remote, state)
        if renamed and not dry_run:   # a different workout under a name the web app has: it goes under a free name
            for stem, new in renamed.items():
                workouts.rename(stem, new, os.path.join(home, "workouts"))
            local = local_files(home)
        elif renamed:   # a dry run plans as if they were renamed
            local = {_moved(p, renamed): v for p, v in local.items()}
        todo = plan(local, remote, state, prefer)
        if held is not None:   # health.md waits for the listener: neither copy moves until they settle it
            for v in todo.values():
                if syncrules.HEALTH in v:
                    v.remove(syncrules.HEALTH)
            report_health = held.get("aside")
        report = {k: list(v) for k, v in todo.items()}
        report.update(conflict_folder=None, refused=[], lost=[], merged=[], clashes=[], health_conflict=report_health,
                      renamed=sorted(renamed.items()))
        for p in todo["conflict"]:
            if syncrules.kind(p) == "health":
                report["health_conflict"] = report["health_conflict"] or "health.md"
            elif syncrules.mergeable(p):
                report["merged"].append(p)
        report["conflict"] = [p for p in todo["conflict"] if syncrules.kind(p) == "whole"]
        if dry_run:
            report.update(sync_audio(site, home, keep_mp3, dry_run=True))
            return report
        new_state = {p: {"version": remote[p][0], "sha": local[p]} for p in todo["same"]}
        for p in todo["conflict"]:   # settled below; until then, as if the site's copy was seen
            new_state[p] = {"version": remote[p][0], "sha": (state.get(p) or {}).get("sha", "")}
        fetched = site.read(todo["pull"] + todo["conflict"])
        _check_named(fetched)
        stamp = (now or datetime.datetime.now()).strftime("%Y-%m-%d-%H%M%S")
        aside = os.path.join(home, "web", "conflicts", stamp)
        pushed = {}   # path -> the bytes sent, for those this sync sends that aren't this computer's file as it was
        for p in todo["pull"]:
            if p not in fetched:   # gone from the site since the listing: the next sync sees it
                continue
            version, data = fetched[p]
            if p == "settings.toml" and p in local:   # this computer's own settings stay this computer's
                data = syncrules.merge_toml(None, _read(home, p).decode("utf-8", "replace"),
                                            data.decode("utf-8", "replace"), [], p, computer_only=True).encode("utf-8")
            with _locked(home, p):
                fileio.atomic_write(_inside(home, p), data)
            new_state[p] = {"version": version, "sha": sha(data)}
        for p in todo["delete_here"]:
            try:
                with _locked(home, p):
                    os.remove(_inside(home, p))
            except FileNotFoundError:
                pass
        for p in todo["conflict"]:
            if p not in fetched:
                continue
            version, theirs = fetched[p]
            ours = _read(home, p)
            k = syncrules.kind(p)
            if k == "health":   # never merged: both kept, and no workout is planned until the listener settles it
                fileio.atomic_write(_inside(aside, p), theirs)
                fileio.atomic_write(os.path.join(home, syncrules.HEALTH_CONFLICT), json.dumps(
                    {"version": version, "aside": os.path.relpath(_inside(aside, p), home).replace(os.sep, "/")}) + "\n")
                new_state.pop(p, None)
                if p in state:
                    new_state[p] = state[p]
                report["health_conflict"] = os.path.relpath(_inside(aside, p), home).replace(os.sep, "/")
                continue
            merged = syncrules.merge(p, _read_base(home, p), ours, theirs)
            if merged is None:   # a whole file changed on both sides: the web app's wins, this computer's goes aside
                fileio.atomic_write(_inside(aside, p), ours)
                data = theirs
            else:
                data = merged.data
                if merged.clashes:
                    fileio.atomic_write(_inside(aside, p), ours)
                    report["clashes"] += merged.clashes
            if data != ours:
                with _locked(home, p):
                    fileio.atomic_write(_inside(home, p), data)
            if data == theirs:
                new_state[p] = {"version": version, "sha": sha(data)}
            else:   # merged: what both now hold goes up, over the version just read
                pushed[p] = (version, data)
            if merged is None or merged.clashes:
                report["conflict_folder"] = aside
        changes = [(p, remote[p][0] if p in remote else None, _read(home, p)) for p in todo["push"]]
        changes += [(p, version, data) for p, (version, data) in pushed.items()]
        changes += [(p, remote[p][0], None) for p in todo["delete_there"] if p in remote]
        written, conflicts, refused = site.write(changes)
        for p, version in written.items():
            if version is not None:
                new_state[p] = {"version": version, "sha": sha(pushed[p][1]) if p in pushed else local[p]}
        report["refused"] = sorted(refused)
        report["lost"] = sorted(conflicts)   # changed on the site during this sync: the next one sees it
        for p in conflicts:
            if p in state:
                new_state[p] = state[p]
        for p in refused:
            new_state.pop(p, None)
        save_state(home, account_key, new_state, getattr(site, "fingerprint", None))
        _save_bases(home, new_state)
        _ignore_web(home)
        if os.path.abspath(home) == os.path.abspath(paths.HOME) and (set(report["pull"]) | set(report["merged"])) & {
                "content.md", "training.md", "workouts/research/interests.jsonl"}:
            _learned_again()
        report.update(sync_audio(site, home, keep_mp3))   # after the files: the build records it places MP3s by
        return report
    finally:
        if app is not None:
            app.sign_out()


def _when(text):
    try:
        t = datetime.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.astimezone()


def audio_plan(here, there, keep):
    """Which workout MP3s go where, from this computer's builds (workouts.builds()), the site's kept MP3s
    ({build_id: {"made_at", ...}}) and how many to hold: the newest `keep` across both, by when each build ran,
    {"send": [build ids this computer has and the site lacks], "fetch": [the site has and this computer lacks, with a
    build record here to place it by], "unplaced": [the same, with no build record here yet]}. Pure."""
    made = {}
    for b, entry in here.items():
        if entry["mp3"]:
            made[b] = entry["made_at"]
    for b, a in there.items():
        when = here[b]["made_at"] if b in here else _when(a.get("made_at"))
        if when is not None:
            made.setdefault(b, when)
    wanted = sorted(made, key=lambda b: made[b], reverse=True)[:keep]
    out = {"send": [], "fetch": [], "unplaced": []}
    for b in wanted:
        if b not in there:
            out["send"].append(b)
        elif not (b in here and here[b]["mp3"]):
            out["fetch" if b in here else "unplaced"].append(b)
    return out


def sync_audio(site, home, keep=None, dry_run=False):
    """Send and fetch the newest workout MP3s (audio_plan), then remove the ones here past keep_mp3 that a delivery
    folder or the site has; what happened, as lists of paths."""
    report = {"mp3_sent": [], "mp3_fetched": [], "mp3_removed": [], "mp3_unplaced": [], "mp3_too_old": []}
    if keep is None:
        import context
        keep = context.keep_mp3(context.profile(), syncing=True)
    listed = site.audio() if keep else None
    if listed is None:   # keep_mp3 = 0 here, or an app that doesn't keep them for sync
        return report
    site_keep, there = listed
    root = os.path.join(home, "workouts")
    here = workouts.builds(root)
    todo = audio_plan(here, there, min(keep, site_keep))
    show = lambda b: os.path.relpath(os.path.join(here[b]["folder"], here[b]["name"] + ".mp3"), home).replace(os.sep, "/")
    report["mp3_unplaced"] = [there[b]["name"] for b in todo["unplaced"]]
    if dry_run:
        report["mp3_sent"] = [show(b) for b in todo["send"]]
        report["mp3_fetched"] = [show(b) for b in todo["fetch"]]
        return report
    for b in todo["send"]:
        entry = here[b]
        with open(entry["mp3"], "rb") as f:
            data = f.read()
        kept = site.send_audio(b, entry["name"], entry["made_at"].isoformat(timespec="seconds"), data)
        report["mp3_sent" if kept else "mp3_too_old"].append(show(b))
    for b in todo["fetch"]:
        data = site.fetch_audio(there[b]["id"])
        if data is None:   # replaced on the site since the listing
            continue
        fileio.atomic_write(_inside(home, show(b)), data)
        report["mp3_fetched"].append(show(b))
    report["mp3_removed"] = [os.path.relpath(p, home).replace(os.sep, "/") for p in workouts.prune_mp3s(keep, root)]
    return report


def linked(account):
    """Whether this computer can sign in to the web app by itself: its key, or a username and password."""
    return bool(account.get("HARMONIC_COMPUTER_KEY")
                or (account.get("HARMONIC_USERNAME") and account.get("HARMONIC_PASSWORD")))


def last_synced(home):
    """(the account, when) of this computer's last sync, or (None, None)."""
    try:
        with open(os.path.join(home, STATE), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None, None
    return (data.get("account"), data.get("synced_at")) if isinstance(data, dict) else (None, None)


def status_lines(home=None, account=None):
    """What doctor says about syncing: linked or not, when and as whom it last synced, and a health.md waiting."""
    home = home or paths.HOME
    account = keys.web_account() if account is None else account
    who, when = last_synced(home)
    when = (when or "").replace("T", " ")[:16]
    if account.get("HARMONIC_COMPUTER_KEY"):
        out = ["  Web app: this computer is linked (its key is in me/.env), so each workout syncs by itself"
               + (f"; last synced {when} as {who}" if who else "; not synced yet")]
    elif linked(account):
        out = ["  Web app: syncs with a username and password" + (f"; last synced {when} as {who}" if who else "")]
    elif who:
        out = [f"  Web app: last synced {when} as {who}, with a sign-in link. Link this computer (Settings > "
               "Account > Computers) and each workout syncs by itself."]
    else:
        out = ["  Web app: not linked (optional): Settings > Account > Computers in the web app, then \"link this "
               "computer\"."]
    held = syncrules.open_health_conflict(home)
    if held is not None:
        out.append("  health.md is waiting: it changed here and on the web app, and no workout is planned until the "
                   "listener says which limits hold (./harmonicfitness sync --settled-health after).")
    return out


def _read_base(home, rel):
    try:
        with open(_inside(os.path.join(home, BASE), rel), "rb") as f:
            return f.read()
    except OSError:
        return None


def _save_bases(home, state):
    """Keep a copy of each mergeable file (and health.md) that both sides now hold, for the next merge to start from;
    drop the copies of files gone from both."""
    root = os.path.join(home, BASE)
    for p, entry in state.items():
        if not (syncrules.mergeable(p) or syncrules.kind(p) == "health"):
            continue
        try:
            data = _read(home, p)
        except OSError:
            continue
        if sha(data) == entry.get("sha") and _read_base(home, p) != data:
            fileio.atomic_write(_inside(root, p), data)
    for base, _, names in os.walk(root):
        for name in names:
            rel = os.path.relpath(os.path.join(base, name), root).replace(os.sep, "/")
            if rel not in state:
                os.remove(os.path.join(base, name))


def _learned_again():
    """Write the `## Learned from you` sections again from the merged interests (they're never merged as text)."""
    try:
        import interests
        interests.apply()
    except errors.PROBLEMS:
        pass


def _ignore_web(home):
    """me/web/ is this computer's own: add it to me/.gitignore when that lacks it, so a backup never commits it."""
    import migrate
    try:
        migrate.update_gitignore(home, migrate.GITIGNORE_ADD_WEB)
    except OSError:
        pass


def main(argv=None):
    import cli
    ap = cli.ArgumentParser(prog="harmonicfitness sync", description=__doc__,
                            formatter_class=__import__("argparse").RawDescriptionHelpFormatter)
    ap.add_argument("--prefer", choices=("local", "web"),
                    help="settle a file changed on both sides this way, rather than merging it")
    ap.add_argument("--settled-health", action="store_true",
                    help="health.md changed here and on the web app, and the listener has said which limits hold: "
                         "send this computer's copy")
    ap.add_argument("--dry-run", action="store_true", help="say what would change; change nothing")
    ap.add_argument("--switch-account", action="store_true",
                    help="sync with an account other than the one this computer last synced with (merges both)")
    ap.add_argument("--if-linked", action="store_true",
                    help="only on a linked computer, saying nothing otherwise; never stops (a workout's own sync)")
    ap.add_argument("--link", action="store_true",
                    help="sign in with the one-time link on the clipboard (Settings > Account in the web app), for an "
                         "app that signs in through Clerk")
    args = ap.parse_args(argv)
    link = keys.read_clipboard().strip() if args.link else None
    if args.link and not link:
        raise errors.UsageError("The clipboard is empty: copy the sign-in link from the web app (Settings > Account) "
                                "and rerun.")
    account = keys.web_account()
    if args.if_linked:
        if paths.WEB or paths.REMOTE or not linked(account):   # not linked: nothing at all, not even a line
            return errors.OK
        try:
            got = sync(account, prefer=args.prefer, dry_run=args.dry_run, settled_health=args.settled_health)
        except errors.PROBLEMS as e:   # the workout goes on with this computer's copy
            _, when = last_synced(paths.HOME)
            print(f"Didn't sync with the web app: {e}" + (f" This computer's files are as of its last sync, "
                  f"{when.replace('T', ' ')[:16]}." if when else ""))
            return errors.OK
    else:
        got = sync(account, prefer=args.prefer, dry_run=args.dry_run, link=link,
                   switch_account=args.switch_account, settled_health=args.settled_health)
    verb = "would be" if args.dry_run else ""
    rows = (("push", "sent to the web app"), ("delete_there", "deleted on the web app"),
            ("pull", "written here from the web app"), ("delete_here", "deleted here"))
    said = False
    for key, what in rows:
        if got[key]:
            said = True
            print(f"{len(got[key])} {verb + ' ' if verb else ''}{what}:")
            for p in got[key]:
                print(f"  {p}")
    if got["renamed"]:
        said = True
        print(f"{len(got['renamed'])} workout folder{'s' if len(got['renamed']) != 1 else ''} made here "
              f"{'would be' if args.dry_run else 'was'} renamed, since the web app has a different workout under "
              "the same name:")
        for old, new in got["renamed"]:
            print(f"  workouts/{old} -> workouts/{new}")
    if got["merged"]:
        said = True
        print(f"{len(got['merged'])} changed on both sides, {'would be ' if args.dry_run else ''}merged:")
        for p in got["merged"]:
            print(f"  {p}")
    if got["clashes"]:
        print("Changed differently on both sides, so the web app's was kept (this computer's copy is in "
              f"{paths.show(got['conflict_folder'])}):")
        for c in got["clashes"]:
            print(f"  {c}")
    if got["conflict"]:
        said = True
        print(f"{len(got['conflict'])} changed on both sides" + (":" if args.dry_run else
              f"; the web app's copy kept, this computer's saved in {paths.show(got['conflict_folder'])}:"))
        for p in got["conflict"]:
            print(f"  {p}")
    if got["health_conflict"]:
        said = True
        if args.dry_run:
            print("health.md changed here and on the web app: neither would be sent, the web app's would be saved "
                  "beside this computer's, and no workout planned until you say which limits hold.")
        else:
            print(f"health.md changed here and on the web app. Neither was sent; the web app's is in "
                  f"me/{got['health_conflict']}. No workout is planned until you say which limits hold: change "
                  "health.md here to what's right, then run ./harmonicfitness sync --settled-health.")
    for key, what in (("mp3_sent", "MP3s sent to the web app"), ("mp3_fetched", "MP3s written here from the web app"),
                      ("mp3_removed", "older MP3s removed here (keep_mp3; a delivery folder or the web app has each)")):
        if got[key]:
            said = True
            print(f"{len(got[key])} {what.replace('MP3s ', 'MP3s would be ', 1) if args.dry_run else what}:")
            for p in got[key]:
                print(f"  {p}")
    if got["mp3_too_old"]:
        print("Older than the five the web app keeps, so it didn't keep them: " + ", ".join(got["mp3_too_old"]))
    if got["mp3_unplaced"]:
        print("On the web app, with no build record here to place them by yet: " + ", ".join(got["mp3_unplaced"]))
    if got["refused"]:
        print("The web app refused (it doesn't keep these, or they're too large): " + ", ".join(got["refused"]))
    if got["lost"]:
        print("Changed on the web app during this sync, left for the next one: " + ", ".join(got["lost"]))
    if not said:
        print(f"In step: {len(got['same'])} files the same here and on the web app.")
    return errors.OK


if __name__ == "__main__":
    import cli
    sys.exit(cli.run(main))
