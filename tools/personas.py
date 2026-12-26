"""Coaches: the eight local coaches HarmonicFitness ships, and the listener's own web coaches.

    coaches/coach-amy-local/       (in the engine: one of the eight, chosen, never made by the listener)
      persona.md          settings (name, aliases, description, [voice], [character]); coaches/roster.toml makes it
      voice.safetensors   its Phonon voice file, which every build speaks with
      cues/               its recorded counts and cues ([count 5 go], [cue rest]: tools/counts.py)
      pace.json           its pace, measured from its sample and two drafts' lines (this computer's renders add to
                          it in voice-pace.json)
      sample.mp3          45 seconds of it, for choosing

    me/coaches/coach-robin-gemini/ (the listener's own: a web coach)

render.py gets a voice dict from voice_for(): a local coach's voice file, the pinned Phonon model and the
coach's pace file. A local coach renders only locally.

A web coach (kind = "web") has no clip: a voice a service designed and saved (service, voice_id, model,
style), which it speaks only through that service (cloud.voice_for), described by its [voice] table, with how
it talks in [character], and the approved audition kept as sample.mp3. Coaches no longer in use move to
coaches/.archive/ (out of the list, still found by name for old log lines); auditions in progress live in
coaches/.auditions/. Every dot folder is left out.
"""
import hashlib
import os
import re
import sys
import unicodedata
from dataclasses import dataclass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import context  # noqa: E402
import counts  # noqa: E402
import paths  # noqa: E402
import voice  # noqa: E402
import voices  # noqa: E402
from paths import show  # noqa: E402
import errors  # noqa: E402

LOCAL_ENGINES = ("phonon",)
VOICE_PARTS = (("who", ""), ("sound", ""), ("energy", ""), ("pace", "Pace: "), ("avoid", "Avoid: "))


def slug(name):
    """A folder name for a coach: ASCII, lowercase, words joined by hyphens ("Coach Zoë" -> coach-zoe)."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    ascii_name = re.sub(r"['’`]", "", ascii_name.lower())
    return re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-") or "coach"


def folder_for(name, where, folder=None):
    """Where coach `name` lives: the folder of a coach already called that, else a new <slug>-<where>, where
    `where` is "local" or the web coach's service (coach-maya-fish, coach-mike-local)."""
    base = folder or paths.PERSONAS
    found = find(name, all(base))
    return found.folder if found else os.path.join(base, f"{slug(name)}-{where}")


@dataclass
class Persona:
    slug: str
    folder: str
    settings: dict
    prose: str

    @property
    def path(self):
        return os.path.join(self.folder, "persona.md")

    @property
    def name(self):
        return str(self.settings.get("name") or self.slug)

    @property
    def aliases(self):
        return [a.strip() for a in context.str_list(self.settings.get("aliases")) if a.strip()]

    @property
    def description(self):
        return str(self.settings.get("description") or "")

    @property
    def placeholder(self):
        """A stand-in coach, used until the listener makes their own."""
        return bool(self.settings.get("placeholder"))

    @property
    def voice_file(self):
        """A local coach's Phonon voice, made once by the maintainer (tools/coachmaker/)."""
        return os.path.join(self.folder, "voice.safetensors")

    @property
    def has_voice(self):
        return os.path.exists(self.voice_file)

    @property
    def shipped(self):
        """One of the eight local coaches the engine ships (coaches/), not the listener's own."""
        return os.path.dirname(os.path.abspath(self.folder)) == os.path.abspath(paths.SHIPPED)

    @property
    def home_folder(self):
        """Where what's made for this coach is written: its own folder, or for a stock web coach
        me/coaches/<slug>/ (the voice made in the listener's account), which then wins over the stock copy."""
        return os.path.join(paths.PERSONAS, self.slug) if self.shipped else self.folder

    @property
    def pace_file(self):
        """Where renders record this coach's pace: beside it; for a stock local coach, the shared voice-pace.json
        beside the clip cache, so a build never writes into the engine and me/coaches/ holds only the
        listener's own coaches (the shipped pace.json is read until this computer's first render:
        voices._with_seed)."""
        if self.shipped and not self.pending:   # a stock local coach, or a stock web coach that ships made
            return paths.PACE_FILE
        return os.path.join(self.home_folder, "pace.json")

    @property
    def shipped_pace(self):
        return os.path.join(self.folder, "pace.json")


    def table(self, name):
        t = self.settings.get(name)
        return t if isinstance(t, dict) else {}

    @property
    def kind(self):
        """"web" (a voice a service designed) or "local" (a clip every engine copies); unset reads as "local", and
        any case goes ("Web"). Anything else raises errors.CoachError: a misspelt kind must never read as local."""
        v = self.settings.get("kind")
        if v is None or v == "":
            return "local"
        kind = v.strip().casefold() if isinstance(v, str) else None
        if kind not in ("local", "web"):
            raise errors.CoachError(f"{self.name}'s persona.md says kind = {v!r}; write \"local\" or \"web\" "
                                    f"({show(self.path)})")
        return kind

    @property
    def is_web(self):
        return self.kind == "web"

    def _text(self, key):
        v = self.settings.get(key)
        return str(v) if v not in (None, "") else None

    @property
    def service(self):
        return self._text("service")

    @property
    def voice_id(self):
        return self._text("voice_id")

    @property
    def model(self):
        """The service's model, or None for the default in knowledge/services.toml."""
        return self._text("model")

    @property
    def style(self):
        """Gemini only: a short constant style annotation, or empty."""
        return str(self.settings.get("style") or "")

    @property
    def pending(self):
        """What's still to do before this web coach can speak ("design"), or None."""
        return self._text("pending")

    @property
    def voice(self):
        """[voice]: what the services design or match from."""
        return self.table("voice")

    @property
    def character(self):
        """[character]: what the script writer follows."""
        return self.table("character")

    @property
    def sample(self):
        """The approved audition sample of a web coach."""
        return os.path.join(self.folder, "sample.mp3")


def load(folder):
    p = context.persona(os.path.join(folder, "persona.md"))
    return Persona(os.path.basename(folder), folder, p.settings, p.body)


def _archive(folder=None):
    return os.path.join(folder or paths.PERSONAS, ".archive")


def persona_dirs(folder):
    """The coach folders in `folder` (each holds a persona.md), sorted; dot folders (the archive, auditions)
    are left out. The one listing check and migrate use too."""
    if not os.path.isdir(folder):
        return []
    return sorted(d for d in os.listdir(folder)
                  if not d.startswith(".") and os.path.exists(os.path.join(folder, d, "persona.md")))


def find(name, pool, hidden=()):
    """The coach in `pool` that `name` means (a folder name, a name or an alias, in any case), or None. A name
    wins over an alias: a listener's own Coach Maya stays theirs, though a stock coach answers to that old name.
    `hidden` (shadowed()) is reached last, by its folder name or its aliases only: a stock coach whose name a
    listener's own coach took still answers to its old names and to handle(), so a log naming one stays on that
    free local coach."""
    want = name.strip().lower()
    return next((p for p in pool if _match(p, name, aliases=False)), None) \
        or next((p for p in pool if _match(p, name)), None) \
        or next((p for p in hidden if want == p.slug or want in (a.lower() for a in p.aliases)), None)


def handle(name, where):
    """What the coach in folder `where` is passed on and logged by (get coach, a build's record): its name, or, when
    it is a shipped stock coach a listener's own coach hides by that name (shadowed()), its folder name, which
    lookup() finds again. A listener's own coach, a made copy of a stock web coach in its folder name included,
    always keeps its name."""
    if not where or os.path.dirname(os.path.abspath(where)) != os.path.abspath(paths.SHIPPED):
        return name
    slug = os.path.basename(os.path.normpath(where))
    return slug if any(p.slug == slug for p in shadowed()) else name


def load_all(folder):
    found = []
    for d in persona_dirs(folder):
        try:
            found.append(load(os.path.join(folder, d)))
        except errors.PROBLEMS as e:   # one coach file the tools can't read hides no other coach; check names it
            print(f"Skipped the coach in {show(os.path.join(folder, d))}: {e.code}", file=sys.stderr)
    return found


def all(folder=None):
    """Every coach, by name: the listener's own in me/coaches/ and, unless another folder is named, the ten the
    engine ships in coaches/ (a coach of the listener's own wins on a name clash). Dot folders (the archive,
    auditions) are left out."""
    found = load_all(folder or paths.PERSONAS)
    if folder is None:
        names = {p.name.lower() for p in found}
        found += [p for p in load_all(paths.SHIPPED) if p.name.lower() not in names]
    return sorted(found, key=lambda p: p.name.lower())


def shadowed(folder=None):
    """The stock coaches a coach of the listener's own hides by taking its name (all() leaves them out), found
    only by their folder names and old-name aliases (find's `hidden`; handle() hands them on by folder name).
    None when another folder is named."""
    if folder is not None:
        return []
    names = {p.name.lower() for p in load_all(paths.PERSONAS)}
    return [p for p in load_all(paths.SHIPPED) if p.name.lower() in names]


def _match(p, name, aliases=True):
    want = name.strip().lower()
    return (want in (p.slug, p.name.lower()) or slug(name) in (p.slug, slug(p.name))   # coach-maya finds coach-maya-fish
            or (aliases and want in (a.lower() for a in p.aliases)))


class UnknownCoach(errors.UsageError):
    """No coach by that name, alias or folder (exit 64: the command named the wrong coach)."""


def lookup(name, folder=None, archived=False):
    """A coach by folder name, name or alias, in any case; with `archived`, the archive too (for names read
    from the log). Stops with the coaches there are on a miss."""
    found = all(folder)
    p = find(name, found, shadowed(folder))
    if p is not None:
        return p
    old = find(name, all(_archive(folder)))
    if old is not None and archived:
        return old
    there = ", ".join(p.name for p in found) or "none yet (the coach skill makes one)"
    if old is not None:
        raise errors.CoachError(f"{old.name} is archived. Coaches: {there} (in {show(folder or paths.PERSONAS)}).")
    raise UnknownCoach(f"No coach '{name}'. Coaches: {there} (in {show(folder or paths.PERSONAS)}).")


def archive(p):
    """Move coach `p` to coaches/.archive/ (out of the list, still found by lookup(archived=True)).
    Returns its new folder."""
    import shutil
    if p.shipped:
        raise errors.CoachError(f"{p.name} ships with HarmonicFitness and can't be archived; just choose another coach.")
    base = os.path.join(os.path.dirname(p.folder), ".archive")
    dest, n = os.path.join(base, p.slug), 2
    while os.path.exists(dest):
        dest, n = os.path.join(base, f"{p.slug}-{n}"), n + 1
    os.makedirs(base, exist_ok=True)
    shutil.move(p.folder, dest)
    return dest


def set_setting(p, dotted, value):
    """Set one of coach `p`'s settings, `dotted` as <table>.<key> (elevenlabs.model) or a plain key
    (description), keeping its prose. A stock coach's settings live in the engine (coaches/roster.toml), and a
    local coach's sound is its voice file: both are refused (errors.CoachError)."""
    if p.shipped:
        raise errors.CoachError(f"{p.name} ships with HarmonicFitness, so its settings live in the engine "
                                "(coaches/roster.toml).")
    table, _, key = dotted.rpartition(".")
    if table == "local" or not p.is_web:
        raise errors.CoachError("A local coach's sound is set by the voice file it ships with; there's nothing to set.")
    context.set_persona_setting(p.path, table or None, key, value)


def voice_description(voice):
    """The design description a service gets, from a [voice] table: "{who}. {sound}. {energy}. Pace: {pace}.
    Avoid: {avoid}." (empty parts left out)."""
    parts = [(label, str(voice.get(key) or "").strip().rstrip(".")) for key, label in VOICE_PARTS]
    return " ".join(f"{label}{text}." for label, text in parts if text)


_clip_keys = {}   # per process: (path, size, mtime) of the voice file, and its slow -> key


def slow(p):
    """How much slower than its natural pace a local coach speaks: its [local] slow, else voices.SLOW."""
    value = p.table("local").get("slow")
    return float(voices.SLOW if value is None else value)


def clip_key(p):
    """A local coach's identity in every pace and cache key: the voice file it speaks from (voice.safetensors)
    and its slow, so a remade voice, or a changed pace, renders afresh. Returned as (key, None), the shape the
    voice dict's key has always had. Kept per process while the file is unchanged, since every voice_for asks."""
    st = os.stat(p.voice_file)
    stamp = (p.voice_file, st.st_size, st.st_mtime_ns, slow(p))
    if stamp not in _clip_keys:
        with open(p.voice_file, "rb") as f:
            raw = f.read() + f"|slow={slow(p)}".encode()
        _clip_keys[stamp] = hashlib.sha256(raw).hexdigest()[:12], None
    return _clip_keys[stamp]


def voice_for(p, route, pending=False):
    """The voice dict render.py, the lint and the engines take, for coach `p` on `route`. A web coach speaks
    through its own service whatever `route` says; a local coach only on the local route."""
    if p.is_web:
        import cloud
        return cloud.voice_for(p, p.service, pending)
    if route != "local":
        raise errors.CoachError(f"{p.name} is a local coach: a local coach renders only locally, not on {route}. "
                         "A web coach (the coach skill makes one) speaks through a web service.")
    if not p.has_voice and p.shipped:
        raise errors.CoachError(f"{p.name} is missing its voice file ({show(p.voice_file)}): update HarmonicFitness (git pull).")
    return _local(p)


def _local(p):
    local = p.table("local")
    engine = local.get("engine") or "phonon"
    if engine not in LOCAL_ENGINES or not p.shipped:
        raise errors.CoachError(f"{p.name} is a local coach of your own ({show(p.folder)}), and since HarmonicFitness 0.15.0 "
                         "local coaches are the eight it ships (./harmonicfitness coaches lists them; ./harmonicfitness migrate "
                         "archives older ones). A voice of your own is a web coach: the coach skill makes one.")
    if not p.has_voice:
        raise errors.CoachError(f"{p.name} has no voice file ({show(p.voice_file)}): update HarmonicFitness (git pull).")
    if not local.get("voice_id"):
        raise errors.CoachError(f"{p.name} names no voice ([local] voice_id in {show(p.path)}): update HarmonicFitness "
                                "(git pull).")
    model, revision = voices.LOCAL_MODELS[engine]
    if paths.SITE_QWEN:   # the site, speaking through a web service: the same coach, their other voice
        import cloud
        return cloud.site_voice(p)
    key, _ = clip_key(p)
    made = voice.LocalVoice(
        name=p.name, persona=p.slug, engine=engine, backend="phonon", route="local", model=model,
        revision=revision, quant=voices.PHONON_QUANT, voice_file=p.voice_file, voice_id=local.get("voice_id"),
        slow=slow(p), key=key, pace_file=p.pace_file,
        pace_seed=p.shipped_pace if p.shipped else None, cues=counts.folder(p.folder)).as_dict()
    if paths.VOICE_URL:   # spoken by the voice service (tools/voiceclient.py), not this computer's engine
        made.update(backend="remote")   # the address and its token are read where they're sent (voiceclient)
    return made
