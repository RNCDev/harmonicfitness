#!/bin/sh
# Set up HarmonicFitness on this computer: the Python environment, your context folder, the privacy
# hook and the voice models. Safe to rerun; it skips what's already done. Run it as ./harmonicfitness setup.
#
#   ./harmonicfitness setup               # environment, me/ from me.example/, and where local voices run
#                                   # here, the local voice (Phonon) and the take checker
#   ./harmonicfitness setup --local       # the same, but stop with the reason if local voices can't run here
#   ./harmonicfitness setup --no-models   # the base environment (keeping a local engine already
#                                   # installed), me/ and the hook; no models (the setup skill
#                                   # runs this first, then fetches what the listener picks)
#   ./harmonicfitness setup --install-uv  # first install uv with Astral's official installer (no admin
#                                   # rights needed), then set up as above
#
# It starts with the readiness check (./harmonicfitness doctor), which says what this computer can do.
# Needs uv (https://docs.astral.sh/uv/), which fetches the right Python itself. ffmpeg comes with
# the Python environment when it isn't installed, and git is needed only for the privacy hook and
# ./harmonicfitness backup, so a zip download sets up too.
#
# The local voice downloads once from Hugging Face (no account or login needed) into models/ (or
# HARMONICFITNESS_MODELS): about 0.1 GB for
# Phonon's public model and 0.67 GB for the speech recognizer that checks each take (Parakeet through
# ONNX, int8), the same on every computer. The voice comes first: a workout can render once it's in, and one built
# while the checker is still downloading goes unchecked by ear (the build says so). Rendering works offline after that. An existing context folder is
# brought up to this version's format (./harmonicfitness migrate), backed up first; ./harmonicfitness models then lists
# the models older versions downloaded that nothing uses now.
#
# On Claude Code on the web (CLAUDE_CODE_REMOTE=true) there's no local engine: cloud voices only.
#
# Test-only: HARMONICFITNESS_UV is the uv to run, and HARMONICFITNESS_PYTHON the Python the tools run under.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
CONTEXT="${HARMONICFITNESS_HOME:-$ROOT/me}"
cd "$ROOT"
. "$HERE/common.sh"
UV_INSTALL="$(uv_install_for "$(detect_os)")"

if [ "$1" = "--install-uv" ]; then
  shift
  if [ -n "$(find_uv)" ]; then
    echo "uv is already installed: $(find_uv)"
  else
    echo "Installing uv with Astral's official installer: $UV_INSTALL"
    sh -c "$UV_INSTALL"
  fi
fi

echo "0. This computer (./harmonicfitness doctor)"
sh "$HERE/doctor.sh" --short | sed 's/^/   /'

UV="$(find_uv)"
if [ -z "$UV" ]; then
  echo
  echo "uv is missing. It's the tool that makes HarmonicFitness's Python environment, and it installs"
  echo "without admin rights: ./harmonicfitness setup --install-uv (Claude Code can run it for you), which runs"
  echo "Astral's official installer: $UV_INSTALL"
  exit 1
fi

# The local voice (Phonon through ptts, and the take checker) is the "local" extra, installed where the readiness
# check says it runs (any computer with a ptts wheel). It's remembered in .venv/.harmonicfitness-extra, since a sync without it would uninstall it.
FACTS="$(sh "$HERE/doctor.sh" --facts)"
fact() { echo "$FACTS" | sed -n "s/^$1=//p"; }
LOCAL="$(fact local)"; LOCAL_ENGINE="$(fact local_engine)"; LOCAL_REASON="$(fact local_reason)"
MARKER=".venv/.harmonicfitness-extra"
INSTALLED="$(cat "$MARKER" 2>/dev/null || true)"
# Older setups remembered "cpu" or "cuda" (PyTorch's two builds), and before 0.15.0 "mlx": the one "local" extra replaces them.
[ -z "$INSTALLED" ] || INSTALLED=local
case "$1" in
  --no-models) WANT="$INSTALLED" ;;   # the base, keeping a local engine already installed
  --local)
    if [ "$LOCAL" = no ] && [ -z "$INSTALLED" ]; then
      echo "Local voices don't run on this computer: $LOCAL_REASON"
      exit 1
    fi
    WANT="${INSTALLED:-$LOCAL_ENGINE}"; [ "$LOCAL" = no ] || WANT="$LOCAL_ENGINE" ;;
  *) [ "$LOCAL" = no ] && WANT="$INSTALLED" || WANT="$LOCAL_ENGINE" ;;   # a floor never uninstalls an engine
esac
# A profile whose render list leaves out "local" (cloud voices only) gets no local engine from a plain
# run; one already installed stays. The tools read the list where an environment exists to run them; on a
# computer with none yet (a me/ restored from backup) the list is read from the file itself: this-computer.toml,
# else (a folder from before 0.101.0) settings.toml.
PY_NOW="$(venv_python)"
if [ -n "$PY_NOW" ]; then RENDER_LIST="$("$PY_NOW" tools/context.py get routes 2>/dev/null | tr '\n' ' ' || true)"
else
  RENDER_LIST="$(render_routes_from_file "$CONTEXT/this-computer.toml" | tr '\n' ' ')"
  [ -n "$RENDER_LIST" ] || RENDER_LIST="$(render_routes_from_file "$CONTEXT/settings.toml" | tr '\n' ' ')"
fi
if [ -z "$1" ] && [ -n "$RENDER_LIST" ] && ! echo " $RENDER_LIST " | grep -q ' local '; then
  echo "   The render list (this-computer.toml) has no \"local\", so the local engine isn't installed (./harmonicfitness setup --local adds it)."
  WANT="$INSTALLED"
fi

echo "1. Python environment (.venv, pinned by uv.lock)${WANT:+, with the local voices ($WANT)}"
"$UV" sync --frozen ${WANT:+--extra "$WANT"}   # also rebuilds a .venv copied from another computer
if [ -n "$WANT" ]; then
  mkdir -p .venv && echo "$WANT" > "$MARKER"
fi
if [ "$LOCAL" = no ] && [ "$1" != "--no-models" ]; then
  echo "   No local voices on this computer: $LOCAL_REASON"
fi
PY="$(venv_python)"
"$PY" tools/ffmpeg.py | sed 's/^/   /' || true
# The context folder as every tool finds it (tools/paths.py): HARMONICFITNESS_HOME, else me/, else (on Claude
# Code on the web) the private repo attached beside the engine.
CONTEXT="$("$PY" -c "import sys; sys.path.insert(0, 'tools'); import paths; print(paths.HOME)" 2>/dev/null || echo "$CONTEXT")"

echo "2. Your context folder ($CONTEXT)"
if [ -e "$CONTEXT/profile.md" ]; then
  echo "   already there; brought up to this version's format if it was older (backed up first):"
  MIGRATE_OUT="$("$PY" tools/migrate.py 2>&1)" && MIGRATED=0 || MIGRATED=$?
  echo "$MIGRATE_OUT" | sed 's/^/   /'
  if [ "$MIGRATED" -ne 0 ] && ! echo "$MIGRATE_OUT" | grep -q "Backed up the originals\|already at schema"; then
    echo "   The context folder wasn't brought up to date, so setup stopped here: fix what it says above, then rerun."
    exit 1
  fi
  if [ ! -e "$CONTEXT/.gitignore" ]; then
    cp "$ROOT/me.example/.gitignore" "$CONTEXT/.gitignore"
    echo "   added .gitignore, for keeping it as its own private repo (./harmonicfitness backup)"
  fi
  if ! grep -qxF '.env' "$CONTEXT/.gitignore"; then
    printf '%s\n' "# API keys for cloud voices (./harmonicfitness keys): never committed, never pushed." ".env" >> "$CONTEXT/.gitignore"
    echo "   .gitignore now leaves out .env, where cloud voice keys go"
  fi
  if ! grep -qxF 'workouts/.logs/backup-remote.json' "$CONTEXT/.gitignore"; then
    printf '%s\n' "# This computer's note of which GitHub remote it confirmed private (./harmonicfitness backup): its own, never pushed." "workouts/.logs/backup-remote.json" >> "$CONTEXT/.gitignore"
    git -C "$CONTEXT" rm -q --cached --ignore-unmatch workouts/.logs/backup-remote.json 2>/dev/null || true
    echo "   .gitignore now leaves out the backup's note of your private remote"
  fi
else
  mkdir -p "$CONTEXT"
  cp -R "$ROOT/me.example/." "$CONTEXT/"
  find "$CONTEXT" -name .gitkeep -delete
  echo "   copied from me.example/. Fill it in by asking Claude Code to \"set me up\"."
fi

echo "3. Privacy guard (a git pre-push hook that refuses to push me/ in any commit)"
if ! command -v git >/dev/null 2>&1; then
  echo "   skipped: git isn't installed. Only this hook and ./harmonicfitness backup need it."
elif [ "$(in_git)" != yes ]; then
  echo "   skipped: this folder isn't a git checkout (a zip download?), so there's nothing to push from it."
  echo "   ./harmonicfitness backup needs git too."
else
  HOOKS_NOW="$(git config --get core.hooksPath 2>/dev/null || true)"
  if [ -n "$HOOKS_NOW" ] && [ "$HOOKS_NOW" != tools/hooks ]; then
    echo "   skipped: git already takes its hooks from $HOOKS_NOW; add tools/hooks/pre-push to yours to keep me/ out."
  elif ! git config core.hooksPath tools/hooks 2>/dev/null; then
    echo "   skipped: git's settings can't be changed from here (a sandbox, such as ChatGPT's Codex, protects them)."
    echo "   Rerun ./harmonicfitness setup outside it to add the hook."
  fi
fi

echo "4. Voice models (once, from Hugging Face into models/; no account needed, and its"
echo "   'unauthenticated requests' warning is harmless)"
if [ "$1" != "--no-models" ] && [ -n "$WANT" ]; then
  "$PY" tools/models.py adopt --dry-run --quiet | sed 's/^/   /' || true
fi
if [ "$1" = "--no-models" ]; then
  echo "   skipped (--no-models)"
elif [ -z "$WANT" ]; then
  echo "   skipped: no local voices on this computer"
else
  "$PY" tools/coaches.py download   # Phonon, then the take checker (a build meanwhile renders without it)
fi

echo
echo "Done. Next:"
echo "  - In Claude Code, say \"set up HarmonicFitness\": four questions, a coach to choose from the eight that ship"
echo "    (each has a short sample), then a ten-minute workout (./harmonicfitness check lists anything still to fill in)."
echo "  - Later: \"finish setting me up\" for your interests and feeds, and \"I want a new coach\" for a web voice of your own."
