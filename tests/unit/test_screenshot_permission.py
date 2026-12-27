"""Unit tests for GNOME's screenshot permission in tasks/screenshot.py. No real session is touched."""

import re

import pytest
from invoke import MockContext, Result

from tasks import screenshot


@pytest.mark.parametrize(
    ("answer", "denied"),
    [
        ("({'bash': ['no']}, <byte 0x00>)", True),
        ("({'bash': ['yes']}, <byte 0x00>)", False),
        ("({'org.other.App': ['no']}, <byte 0x00>)", False),
        ("(@a{sas} {}, <byte 0x00>)", False),
        ("", False),
    ],
)
def test_only_a_remembered_no_for_our_shortcuts_counts(answer: str, denied: bool):
    context = MockContext(run={re.compile(r"gdbus call .*PermissionStore\.Lookup .*"): Result(stdout=answer)})
    assert screenshot._denied(context) is denied
