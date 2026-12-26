"""A block draft's blocks: fixed lengths, each paragraph with a role, for code to place on the clock. Pure: no audio
and no files. The draft's format and its refusals are tools/draft.py's, which can't import this module."""
from dataclasses import dataclass

import draft


@dataclass(frozen=True)
class Line:
    role: str   # "cue", or the wrapper's: safety, setup, after, story, extra
    text: str   # as written, [pause] and all, without the wrapper


def is_blocks(text):
    return draft.is_blocks(text)


def lines(seg):
    """One Line per paragraph of a parsed block segment (draft.role_lines)."""
    return [Line(role, text) for role, text in draft.role_lines(seg)]
