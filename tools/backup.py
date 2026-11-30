#!/usr/bin/env python3
"""Commit and push the context folder (me/) when it's its own private git repo.

me/ is ignored by the engine's git. Kept as its own private repo, it has a history and
a copy off this machine; this commits everything in it (its .gitignore leaves out the
clip cache and MP3s) and pushes to the repo's remote. The workout skill runs it last.

A context folder that isn't its own repo is skipped with a note (exit 0), and a remote
that GitHub reports as public is refused: me/ holds health details.

Several computers can share the repo with no web account (docs/sync-design.md): before pushing, backup brings in
what the others pushed and merges it, the logs line by line and the settings one by one (./harmonicfitness
merge-file, set up here in me/.gitattributes and this computer's git), the pulled copy winning a clash. health.md
changed on both is never merged: nothing is pushed, and no workout is planned, until the listener says which limits
hold and runs backup --settled-health. On a computer linked to the web app, the web app is the hub: backup only
pushes, as history.

    ./harmonicfitness backup                                  # commit and push
    ./harmonicfitness backup -m "Workout 2026-10-22 Legs 30 min"
    ./harmonicfitness backup --no-push                        # commit only
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cli  # noqa: E402
import errors  # noqa: E402
import net  # noqa: E402
import paths  # noqa: E402
import syncrules  # noqa: E402
from paths import show  # noqa: E402

GITHUB = re.compile(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?$")


PUSH_TIMEOUT = 300   # seconds a push may take before it's given up


GIT_TIMEOUT = 60     # seconds any other git command may take


def git(home, *args, timeout=GIT_TIMEOUT):
    """git's answer; one that runs past `timeout` is a failure (exit 1) saying so, never a wait without end."""
    # GIT_TERMINAL_PROMPT=0 and ssh's BatchMode: a push that needs a password or a passphrase fails with the
    # reason instead of waiting forever on a prompt nobody sees (an ssh command the listener set is kept)
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    try:
        return subprocess.run(["git", *args], cwd=home, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        waited = f"{timeout // 60} minutes" if timeout >= 120 else f"{timeout} seconds"
        what = "the remote" if args[:1] == ("push",) else f"git {args[0]}"
        return subprocess.CompletedProcess(["git", *args], 1, "", f"no answer from {what} in {waited}")


def _git_ok(home, *args, what):
    """git's answer when it worked; else HarmonicFitnessError naming what couldn't be done, with git's reason."""
    out = git(home, *args)
    if out.returncode:
        reason = (out.stderr or out.stdout).strip().splitlines()
        raise errors.HarmonicFitnessError(f"Not backed up: couldn't {what}" + (f" ({reason[-1]})." if reason else "."))
    return out


def _push(home, args):
    return git(home, *args, timeout=PUSH_TIMEOUT)


KEY_FILE = re.compile(r"(^|\.)env(\.|$)")   # .env, .env.bak, keys.env, x.env.local


def own_repo(home):
    """True when `home` is the top of its own repo, not merely inside the engine's."""
    if not os.path.isdir(home):
        return False
    out = git(home, "rev-parse", "--show-toplevel")
    if out.returncode:
        return False
    return _same(out.stdout.strip()) == _same(home)


def _same(path):
    return os.path.normcase(os.path.realpath(path))


def github_slug(url):
    """'owner/repo' for a GitHub remote URL, else None."""
    m = GITHUB.search(url.strip())
    return m.group(1) if m else None


def visibility(slug):
    """GitHub's word for the repo's visibility (PUBLIC, PRIVATE, INTERNAL), or None when it can't be told.
    gh first; without it (Claude Code on the web), GitHub's API unauthenticated, which answers only for a
    public repo (a private one is a 404, which says nothing for sure)."""
    if shutil.which("gh"):
        try:
            out = subprocess.run(["gh", "repo", "view", slug, "--json", "visibility", "-q", ".visibility"],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
            if out.returncode == 0 and out.stdout.strip():
                return out.stdout.strip().upper()
        except (OSError, subprocess.TimeoutExpired):
            pass
    return _api_visibility(slug)


API = "https://api.github.com/repos/"


def _api_visibility(slug, api=None):
    import json
    import urllib.error
    import urllib.request
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "harmonicfitness-backup"}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")   # Claude Code on the web, CI: an authenticated read sees a private repo
    if token:
        headers["Authorization"] = f"Bearer {token.strip()}"
    req = urllib.request.Request((api or API) + slug, headers=headers)
    try:   # a redirect is followed only on GitHub's own host: the token goes with it
        with net.opener("same-host").open(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return None
    if data.get("private") is False:
        return "PUBLIC"
    return str(data.get("visibility") or "").upper() or None


def _memory_path(home):
    """Where this computer remembers which GitHub remote it confirmed private (under .logs/, which me/.gitignore
    leaves out of the backup itself)."""
    return os.path.join(home, "workouts", ".logs", "backup-remote.json")


def remembered_private(home):
    """The GitHub slug this computer confirmed private before (GitHub said so, or the listener did with
    --unverified), or None."""
    try:
        with open(_memory_path(home), encoding="utf-8") as f:
            data = json.load(f)
        return data.get("slug") if data.get("private") else None
    except (OSError, ValueError):
        return None


def remember_private(home, slug, how):
    import fileio
    fileio.atomic_write(_memory_path(home), json.dumps({"slug": slug, "private": True, "how": how,
                                                       "seen": time.strftime("%Y-%m-%d")}) + "\n")


def push_target(home):
    """(remote, git push arguments), or (None, None) when the repo has no remote."""
    up = git(home, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if up.returncode == 0 and "/" in up.stdout:
        return up.stdout.strip().split("/", 1)[0], ["push"]
    remotes = git(home, "remote").stdout.split()
    if not remotes:
        return None, None
    remote = "origin" if "origin" in remotes else remotes[0]
    return remote, ["push", "-u", remote, "HEAD"]


def merge_rules(home):
    """me/.gitattributes names the merge by kind (syncrules.GITATTRIBUTES), and this computer's git runs it: both
    made sure of, each time (the attributes travel with the repo; the driver's path is this computer's)."""
    path = os.path.join(home, ".gitattributes")
    try:
        with open(path, encoding="utf-8") as f:
            have = f.read().splitlines()
    except FileNotFoundError:
        have = []
    missing = [line for line in syncrules.GITATTRIBUTES if line not in have]
    if missing:
        import fileio
        fileio.atomic_write(path, "\n".join(have + missing).strip("\n") + "\n")
    driver = f'"{os.path.join(paths.ROOT, "harmonicfitness")}" merge-file %O %A %B %P'
    if git(home, "config", "--get", f"merge.{syncrules.GIT_DRIVER}.driver").stdout.strip() != driver:
        git(home, "config", f"merge.{syncrules.GIT_DRIVER}.name", "HarmonicFitness: merged by kind")
        git(home, "config", f"merge.{syncrules.GIT_DRIVER}.driver", driver)


def _aside(home, rel, data):
    """Keep a copy beside the folder (me/web/conflicts/<date>-<time>/, never backed up); its path from me/."""
    import fileio
    where = os.path.join("web", "conflicts", time.strftime("%Y-%m-%d-%H%M%S"), *rel.split("/"))
    fileio.atomic_write(os.path.join(home, where), data)
    return where.replace(os.sep, "/")


def bring_in(home, remote, settled=False):
    """Merge what the other computers pushed (fetch, then merge with the rules by kind). (exit code, what to say):
    ISSUES when health.md changed on both (nothing merged; the other computer's copy saved aside, and planning stops
    until the listener settles it), or when the remote couldn't be reached. With `settled`, this computer's health.md
    is the one the listener chose."""
    branch = git(home, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    got = git(home, "fetch", "-q", remote, timeout=PUSH_TIMEOUT)
    if got.returncode:
        reason = (got.stderr.strip().splitlines() or ["no reason given"])[-1]
        return cli.ISSUES, f"Couldn't fetch from {remote}: {reason}"
    theirs = f"{remote}/{branch}"
    if git(home, "rev-parse", "--verify", "-q", theirs).returncode:
        return cli.OK, ""   # nothing there yet: the first push makes it
    behind = git(home, "rev-list", "--count", f"HEAD..{theirs}").stdout.strip()
    if behind in ("", "0"):
        return cli.OK, ""
    merged = git(home, "merge", "--no-edit", "-q", theirs)
    said = f"Brought in {behind} commit{'s' if behind != '1' else ''} from your other computers."
    if merged.returncode == 0:
        return cli.OK, said
    stuck = [p for p in git(home, "diff", "--name-only", "--diff-filter=U", "-z").stdout.split("\0") if p]
    if not stuck:
        git(home, "merge", "--abort")
        return cli.ISSUES, f"Couldn't merge what the other computers pushed: {(merged.stderr or merged.stdout).strip()}"
    if syncrules.HEALTH in stuck and not settled:   # never merged: both kept, and nothing planned until it's settled
        other = git(home, "show", f"MERGE_HEAD:{syncrules.HEALTH}").stdout
        git(home, "merge", "--abort")
        where = _aside(home, syncrules.HEALTH, other.encode("utf-8"))
        import fileio
        fileio.atomic_write(os.path.join(home, syncrules.HEALTH_CONFLICT),
                            json.dumps({"aside": where, "git": True}) + "\n")
        return cli.ISSUES, (f"health.md changed here and on another computer, so nothing was pushed: the other one's "
                            f"is in me/{where}. No workout is planned until you say which limits hold: change "
                            "health.md here to what's right, then run ./harmonicfitness backup --settled-health.")
    kept = []
    for p in stuck:
        if p == syncrules.HEALTH:   # settled: the listener's choice, this computer's
            git(home, "checkout", "--ours", "--", p)
        else:   # a file no rule merges, changed on both: the pulled copy wins, this computer's goes aside
            kept.append(_aside(home, p, git(home, "show", f":2:{p}").stdout.encode("utf-8")))
            git(home, "checkout", "--theirs", "--", p)
        git(home, "add", "--", p)
    done = git(home, "commit", "-q", "--no-edit")
    if done.returncode:
        git(home, "merge", "--abort")
        return cli.ISSUES, f"Couldn't finish the merge: {(done.stderr or done.stdout).strip()}"
    return cli.OK, said + (f" Changed on both, the other computer's kept; this computer's copies are in "
                           f"me/{os.path.dirname(kept[0])}/." if kept else "")


def backup(home, message, push=True, unverified=False, settled=False):
    """Commit and push; prints what happened and returns an exit code. A GitHub remote whose visibility can't
    be confirmed isn't pushed to unless `unverified` says so."""
    where = show(home)
    if not own_repo(home):
        print(f"{where} isn't its own git repo, so nothing was backed up. To keep it backed up,\n"
              f"make it a private repo: cd {where} && git init && "
              "gh repo create harmonicfitness-me --private --source . --push")
        return cli.OK
    if settled:   # the listener said which limits hold: this computer's health.md goes up
        held = syncrules.open_health_conflict(home)
        if held is not None:
            os.remove(os.path.join(home, syncrules.HEALTH_CONFLICT))
    elif syncrules.open_health_conflict(home) is not None:
        print("health.md is waiting: it changed here and elsewhere, and no workout is planned until you say which "
              "limits hold (change health.md here, then ./harmonicfitness backup --settled-health, or sync "
              "--settled-health with the web app). Nothing was backed up.", file=sys.stderr)
        return cli.ISSUES
    merge_rules(home)
    _git_ok(home, "add", "-A", what="stage the changes")
    staged = _git_ok(home, "diff", "--cached", "--name-only", "-z", what="list the changes").stdout.split("\0")
    tracked = _git_ok(home, "ls-files", "-z", what="list what's backed up").stdout.split("\0")
    keyfiles = sorted({p for p in staged + tracked if p and KEY_FILE.search(os.path.basename(p))})
    if keyfiles:   # API keys never go into the backup, even when the ignore rule is missing or it went in before
        git(home, "reset", "-q")
        print(f"Not backed up: {', '.join(keyfiles)} looks like a key file (.env and its copies hold API keys, "
              f"which never go into the backup). Move it out of {where} or add it to {where}/.gitignore "
              "(one already backed up: git rm --cached <file>, then commit), then rerun.", file=sys.stderr)
        return cli.ISSUES
    quiet = git(home, "diff", "--cached", "--quiet")
    if quiet.returncode not in (0, 1):
        raise errors.HarmonicFitnessError(f"Not backed up: couldn't compare the changes ({quiet.stderr.strip()}).")
    if quiet.returncode == 0:
        print("Nothing new to commit.")
    else:
        out = git(home, "commit", "-q", "-m", message)
        if out.returncode:
            print(f"Commit failed: {(out.stderr or out.stdout).strip()}", file=sys.stderr)
            return cli.ISSUES
        print(f"Committed: {message}")
    if not push:
        return cli.OK
    remote, args = push_target(home)
    if not remote:
        print(f"No remote, so it stays on this machine. To add a private one:\n"
              f"  cd {where} && gh repo create harmonicfitness-me --private --source . --push")
        return cli.OK
    slug = github_slug(git(home, "remote", "get-url", "--push", remote).stdout)
    # GitHub is asked every time (a repo made public since must never get health data); the memory stands in
    # only when GitHub can't say
    seen = visibility(slug) if slug else None
    if slug and seen in ("PRIVATE", "INTERNAL"):
        remember_private(home, slug, "github")
    elif slug and seen is None and remembered_private(home) == slug:
        seen = "PRIVATE"   # confirmed before on this computer: GitHub said so, or the listener did
    if slug and seen == "PUBLIC":
        print(f"Not pushed: github.com/{slug} is public, and this folder holds health details. "
              "Make it private (gh repo edit --visibility private) and rerun.", file=sys.stderr)
        return cli.ISSUES
    if slug and seen is None:
        if not unverified:
            print(f"Not pushed: couldn't confirm github.com/{slug} is private (gh isn't signed in here, or GitHub "
                  "didn't answer; a GH_TOKEN in the environment would let it). Check it at github.com, then rerun with "
                  "--unverified to push anyway; this computer remembers the answer for this remote.", file=sys.stderr)
            return cli.ISSUES
        remember_private(home, slug, "listener")
    if not slug:
        print(f"({remote} isn't on GitHub, so its visibility can't be checked here; make sure it's private.)")
    import keys
    import websync
    if not websync.linked(keys.web_account()):   # no web app as the hub: the other computers' changes come in first
        code, said = bring_in(home, remote, settled=settled)
        if said:
            print(said, file=sys.stderr if code else sys.stdout)
        if code:
            return code
        if said and os.path.abspath(home) == os.path.abspath(paths.HOME):
            websync._learned_again()   # the Learned sections from the merged interests
    out = _push(home, args)
    if out.returncode:
        reason = (out.stderr.strip().splitlines() or ["no reason given"])[-1]
        print(f"Push to {remote} failed: {reason}\n"
              "If another computer pushed at the same moment, run it again.", file=sys.stderr)
        return cli.ISSUES
    print(f"Pushed to {remote}.")
    return cli.OK


def main(argv=None):
    ap = cli.ArgumentParser(prog="harmonicfitness backup", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-m", "--message", help="the commit message (default: HarmonicFitness and the date and time)")
    ap.add_argument("--no-push", action="store_true", help="commit only")
    ap.add_argument("--unverified", action="store_true",
                    help="push even when GitHub won't say whether the remote is private (you checked)")
    ap.add_argument("--settled-health", action="store_true",
                    help="health.md changed here and on another computer, and the listener has said which limits "
                         "hold: this computer's goes up")
    args = ap.parse_args(argv)
    message = args.message or time.strftime("harmonicfitness %Y-%m-%d %H:%M")
    return backup(paths.HOME, message, push=not args.no_push, unverified=args.unverified,
                  settled=args.settled_health)


if __name__ == "__main__":
    sys.exit(cli.run(main))
