"""Collator's own test helpers, with this add-on in use."""
import os
from unittest import mock

from _helpers import PROFILES, TempCache as _TempCache  # noqa: F401  Collator's tests/_helpers.py
from collator import addons
from collator_finance import ROOT


class TempCache(_TempCache):
    """A temporary cache and settings folder in which this add-on was added."""

    def __enter__(self):
        super().__enter__()
        addons.add(ROOT)
        return self


def _environment(**more):
    marks = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "OPENCODE_SESSION_ID", "COLLATOR_ASSISTANT", "EE_ASSISTANT")
    return mock.patch.dict(os.environ, {**{k: v for k, v in os.environ.items() if k not in marks}, **more}, clear=True)


def person():
    """What follows runs as it would in the person's own terminal."""
    return _environment()


def assistant():
    """What follows runs as it would for an assistant."""
    return _environment(COLLATOR_ASSISTANT="1")
