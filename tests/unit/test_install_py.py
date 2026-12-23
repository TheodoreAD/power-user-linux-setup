"""install.py, the Windows entry point. What it does to a machine is tested in a clean VM
(`inv vm.run windows`); here is what has to hold before it gets that far."""

import ast
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

import install

_SOURCE = Path(install.__file__)


def test_it_imports_nothing_but_the_standard_library():
    """It runs before there is a clone or an environment to import anything else from."""
    tree = ast.parse(_SOURCE.read_text(encoding="utf-8"))
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imported |= {node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}

    assert {name.partition(".")[0] for name in imported} <= sys.stdlib_module_names


@pytest.fixture
def published(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    """PyPI, holding one version of invoke; change the contents to break it."""
    wheel = tmp_path / "published.whl"
    with zipfile.ZipFile(wheel, "w") as z:
        z.writestr("invoke/__init__.py", "")
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
    files = [
        {"packagetype": "sdist", "url": "sdist", "digests": {"sha256": ""}},
        {"packagetype": "bdist_wheel", "url": "wheel", "digests": {"sha256": digest}},
    ]
    contents = {install.INVOKE_INDEX: json.dumps({"urls": files}).encode(), "wheel": wheel.read_bytes()}
    monkeypatch.setattr(install, "download", lambda url, dest: dest.write_bytes(contents[url]))
    return contents


def test_invoke_is_unpacked_from_its_wheel(published: dict[str, bytes], tmp_path: Path):
    assert (install.fetch_invoke(tmp_path) / "invoke" / "__init__.py").is_file()


def test_a_wheel_that_is_not_the_published_one_is_refused(published: dict[str, bytes], tmp_path: Path):
    published["wheel"] += b"x"

    with pytest.raises(SystemExit, match="checksum"):
        _ = install.fetch_invoke(tmp_path)


def test_a_folder_that_is_not_a_clone_is_left_alone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "argv", ["install.py", "--yes"])
    monkeypatch.setattr(install, "CLONE", tmp_path)
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: pytest.fail("started something"))

    with pytest.raises(SystemExit, match="not a clone"):
        install.main()


def test_it_sends_a_linux_user_to_install_sh(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(sys, "argv", ["install.py"])

    with pytest.raises(SystemExit, match=r"install\.sh"):
        install.main()
