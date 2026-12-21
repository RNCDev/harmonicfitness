"""The problems the engine reports, as exceptions a caller can tell apart.

Library code raises one of these; it never exits the process. Each carries the exit code the command ends
with (1 unless it says otherwise; tools/cli.py says what each means), which cli.run reads, printing the message
on stderr. A caller that wants to carry on past a problem catches the kind it means, or PROBLEMS for any
reported one. The exit codes live here, a module that imports nothing, so library code needn't import cli;
cli re-exports them, and cli.Usage (a SystemExit) is left to argparse and the commands' main functions.
"""

OK, ISSUES, DRIFT, UNMEASURED, SERVICE, USAGE, BUG = 0, 1, 2, 3, 4, 64, 70   # see tools/cli.py


class HarmonicFitnessError(Exception):
    """A problem the listener or the writer must fix. `message` is what they read."""
    exit_code = ISSUES

    def __init__(self, message="", exit_code=None):
        super().__init__(message)
        if exit_code is not None:
            self.exit_code = exit_code

    @property
    def code(self):
        """The message, as SystemExit's `code` was: code that printed `e.code` keeps working."""
        return str(self)


class UsageError(HarmonicFitnessError):
    """The command itself was wrong (exit 64), found below main: an unknown coach, a web coach that can't
    speak here, a draft or an output path that isn't one."""
    exit_code = USAGE


class ContextError(HarmonicFitnessError):
    """A file in the context folder is missing, unreadable, or at a schema this engine doesn't read."""


class NotFound(UsageError):
    """Something the command named isn't there: a logged workout (64, the command named it wrongly), or its script
    (raised with exit_code=ISSUES). The web app asks for the kind by name (cli.KIND_LINE), so a missing workout is
    its 404 without reading the words."""


class LogRefused(HarmonicFitnessError):
    """log-session refused a session line (its message starts "Not logged:")."""


class CoachError(HarmonicFitnessError):
    """A coach can't be used as asked: archived, no voice yet, the wrong kind for the route, an audition fault."""


class RouteUnavailable(HarmonicFitnessError):
    """No audio route works on this computer (for this coach)."""


class EngineError(HarmonicFitnessError):
    """The local engine or the take checker can't be loaded."""


class VoiceServiceError(EngineError):
    """The voice service (HARMONICFITNESS_VOICE_URL) couldn't speak a build: down, dropped twice, refused or set up
    wrong. Every message starts with DOWN, which the web app reads (webapp.agent.tools) to tell the listener only that
    the service isn't answering, never the details, which are for the maintainer's log."""
    DOWN = "The voice service isn't answering"

    def __init__(self, detail):
        super().__init__(f"{self.DOWN}: {detail}")


class DraftError(HarmonicFitnessError):
    """A draft isn't in the draft format (tools/draft.py)."""


class RenderStopped(HarmonicFitnessError):
    """A render or its encode stopped: a take still dropping a cue, ffmpeg failing, a web render refused."""


class MigrateError(HarmonicFitnessError):
    """The context folder can't be migrated as it stands."""


PROBLEMS = (HarmonicFitnessError,)   # every problem a command reports; catch this to carry on past one
