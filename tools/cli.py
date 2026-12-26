"""Exit codes and the argument parser every tool shares.

The exit codes are the tools' contract with the skills, which branch on them:
    0   done
    1   issues to fix (a lint flag, a missing file, a measurement not on file yet)
    2   the rendered workout ran more than the tolerance over or under plan (render only)
    3   the voice's speaking rate hasn't been measured yet (build, and skeleton --coach)
    4   a cloud voice service refused: the key, the payment or the quota (the listener must act)
    64  the command itself was wrong: a mistyped option, an unknown voice
    70  an engine bug (EX_SOFTWARE): nothing to fix in the draft or the command; report it

Python's argparse exits 2 on a mistyped option, which would read as "the workout ran
long", so every tool parses its arguments with ArgumentParser below, which exits 64.

Every tool's main runs through run(), which turns what it raises into these codes: a Usage
(argparse's or a main's refusal) is 64; an exception carrying an `exit_code` (errors.UsageError, 64,
for an unknown coach or a web coach with no key here; a web service's refusal; a limits row that can't
be read) exits with it; any other SystemExit with a message is 1, the message on stderr. Any other exception is a bug in the
engine: its traceback (with every key value taken out) goes to stderr and the code is 70, so a skill never
reads a crash as a draft to fix.

Output: a command's report goes to stdout; the line saying why it failed (and every message cli.run
prints) goes to stderr. With HARMONICFITNESS_KINDS set (the web app sets it), a reported problem's message is
followed by one more line, "kind: <its class>" (errors.NotFound, errors.UsageError, ...), so a caller tells kinds
apart without reading the words; exit codes are the same either way. A command the skills read for facts may take --json: one JSON object on stdout,
the same facts as the text, with the keys its --help names (coaches list, content plan, coverage, get).

Flag names: --date is a day on record (the session being logged: log-session, content log); --today
only ever means "pretend today is" (planning as of another day: brief, content plan, via today_arg).
No command takes both; test_contract walks every parser to hold this.
"""
import argparse
import os
import sys

import redact   # key values out of a crash's traceback; redact reads keys, which never imports this module
from errors import OK, ISSUES, DRIFT, UNMEASURED, SERVICE, USAGE, BUG   # noqa: F401  (they live in errors.py)


class Usage(SystemExit):
    """The command line itself was wrong (exit 64), raised by argparse or a main. The message
    is the exit code's payload, as with any SystemExit, so code that prints `e.code` still works."""


def run(main, argv=None):
    """Run a tool's main() and return its exit code, mapping what it raises (see above). Every message it prints
    has each key value taken out first. With HARMONICFITNESS_DEBUG set, a reported problem's message is followed by
    its traceback, scrubbed the same way (what it was raised from included)."""
    try:
        code = main() if argv is None else main(argv)
    except Usage as e:
        _say(e.code)
        return USAGE
    except SystemExit as e:
        if e.code is None or isinstance(e.code, int):
            return e.code or OK
        _say(e.code)
        _debug()
        return ISSUES
    except Exception as e:
        code = getattr(e, "exit_code", None)
        if code is None:
            print(_traceback(), file=sys.stderr, end="")
            return BUG
        _say(e)
        _kind(e)
        _debug()
        return code
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    return code or OK


def _say(message):
    print(_scrub(str(message)), file=sys.stderr)


KIND_LINE = "kind: "


def _kind(e):
    """With HARMONICFITNESS_KINDS set, the reported problem's kind on a line of its own, after its message."""
    if os.environ.get("HARMONICFITNESS_KINDS"):
        print(f"{KIND_LINE}{type(e).__name__}", file=sys.stderr)


def _debug():
    """With HARMONICFITNESS_DEBUG set, the current exception's traceback (scrubbed) after its message."""
    if os.environ.get("HARMONICFITNESS_DEBUG"):
        print(_traceback(), file=sys.stderr, end="")


def _scrub(text):
    """`text` with every key value taken out. If scrubbing itself fails, the text is withheld rather than
    printed raw: a key must never reach the terminal."""
    try:
        return redact.scrub(text)
    except Exception as e:
        return f"(a message was withheld: taking key values out of it failed with {type(e).__name__})"


def _traceback():
    """The current exception's traceback, what it was raised from included, with every key value taken out."""
    import traceback
    return _scrub(traceback.format_exc())


def _date(text):
    import datetime
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a date: {text!r} (YYYY-MM-DD)") from None


def _number(kind, text, least, strict):
    import math
    try:
        value = kind(text)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError(f"not a {'whole ' if kind is int else ''}number: {text!r}") from None
    if kind is float and not math.isfinite(value):
        raise argparse.ArgumentTypeError(f"not a finite number: {text!r}")
    if value < least or (strict and value == least):
        raise argparse.ArgumentTypeError(f"must be {'more than' if strict else 'at least'} {least}: {text!r}")
    return value


def positive_int(text):
    """argparse type: a whole number of at least 1 (a count, minutes, days); anything else exits 64."""
    return _number(int, text, 1, False)


def non_negative_int(text):
    """argparse type: a whole number of at least 0 (a seed)."""
    return _number(int, text, 0, False)


def positive_float(text):
    """argparse type: a number above 0 (seconds, hours, gigabytes)."""
    return _number(float, text, 0, True)


def non_negative_float(text):
    """argparse type: a number of at least 0 (cache prune's days, where 0 means every clip)."""
    return _number(float, text, 0, False)


# test_contract holds every numeric option to one of these
NUMBER_TYPES = (positive_int, non_negative_int, positive_float, non_negative_float)


def today_arg(parser):
    """--today: the date to plan for (a datetime.date, None for today); a value that isn't one exits 64."""
    parser.add_argument("--today", type=_date, help="today's date, YYYY-MM-DD (default: today)")


class ArgumentParser(argparse.ArgumentParser):
    """argparse, but a command-line mistake exits 64 (EX_USAGE), never 2."""

    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(USAGE, f"{self.prog}: error: {message}\n")
