"""The native Windows venv shim, run by a real PowerShell: what it leaves behind matters as much as
what it starts, because a `.ps1` shares its caller's environment."""

import shutil
import subprocess
import sys
import venv
from pathlib import Path

import pytest

_SHIM = Path(__file__).resolve().parents[2] / "config" / "venv-shim.ps1"
_PWSH = shutil.which("pwsh")

pytestmark = pytest.mark.skipif(sys.platform != "win32" or _PWSH is None, reason="the shim is for native Windows")


@pytest.mark.parametrize("in_venv", [True, False])
def test_piped_input_and_the_exit_code_pass_through(tmp_path: Path, in_venv: bool):
    shims = tmp_path / "shims"
    shims.mkdir()
    _ = shutil.copy(_SHIM, shims / "python.ps1")
    if in_venv:
        venv.create(tmp_path / ".venv", with_pip=False)
    script = f"""
        $env:PATH = '{shims};' + $env:PATH
        Set-Location '{tmp_path}'
        'import sys; print("piped"); sys.exit(3)' | python -
        $LASTEXITCODE
    """

    assert _PWSH is not None
    result = subprocess.run(
        [_PWSH, "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        text=True,
        check=True,
        # An empty pipe, not DEVNULL: `python` takes NUL for a console and never ends.
        input="",
        timeout=120,
    )

    assert result.stdout.splitlines() == ["piped", "3"]


def test_a_second_call_elsewhere_in_one_session_runs_that_projects_venv(tmp_path: Path):
    shims = tmp_path / "shims"
    shims.mkdir()
    _ = shutil.copy(_SHIM, shims / "python.ps1")
    first, second = tmp_path / "first", tmp_path / "second"
    for project in (first, second):
        venv.create(project / ".venv", with_pip=False)
    script = f"""
        $env:PATH = '{shims};' + $env:PATH
        $env:VIRTUAL_ENV = 'untouched'
        $before = $env:PATH
        Set-Location '{first}'; python -c 'import sys; print(sys.prefix)'
        Set-Location '{second}'; python -c 'import sys; print(sys.prefix)'
        $env:VIRTUAL_ENV
        $env:PATH -ceq $before
    """

    assert _PWSH is not None
    result = subprocess.run(
        [_PWSH, "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True, check=True
    )

    one, two, venv_variable, path_unchanged = result.stdout.splitlines()
    assert Path(one).resolve() == (first / ".venv").resolve()
    assert Path(two).resolve() == (second / ".venv").resolve()
    assert (venv_variable, path_unchanged) == ("untouched", "True")
