"""What upstream publishes today, asked without changing anything here, and which packages a lock can
hold at all. `inv upgrade` and `inv versions.lock-shipped` read it."""

import json
import os
import re
import subprocess
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import cast

from . import apm_skills, apt, util, versions

_BUCKETS = {
    "main": "ScoopInstaller/Main",
    "extras": "ScoopInstaller/Extras",
    "nerd-fonts": "matthewjberger/scoop-nerd-fonts",
    "tilt-dev": "tilt-dev/scoop-bucket",
}
_AT_ONCE = 8
_SECONDS = 60


class LookupFailed(Exception):
    """Upstream did not say. One package's problem, never the whole run's."""


# ---------------------------------------------------------------------------
# What a lock can hold
# ---------------------------------------------------------------------------

_NEVER = {
    util.PackageMethod.APT: "apt decides the version, and `apt upgrade` moves it",
    util.PackageMethod.APT_REPO: "apt decides the version, and `apt upgrade` moves it",
    util.PackageMethod.SCRIPT: "its vendor's installer takes the newest, and most such tools update themselves",
    util.PackageMethod.INSTALLER: "its vendor's installer takes the newest, and it updates itself",
    util.PackageMethod.GIT_CLONE: "a clone of the default branch",
    util.PackageMethod.GNOME_EXTENSION: "extensions.gnome.org picks the version for this GNOME; `inv gnome.update`",
}


_VERSIONED = {
    *_NEVER,
    util.PackageMethod.UV_TOOL,
    util.PackageMethod.SCOOP,
    util.PackageMethod.NVM,
    util.PackageMethod.DEB_GITHUB,
    util.PackageMethod.DEB_URL,
    util.PackageMethod.ARCHIVE,
    util.PackageMethod.BINARY,
}


def pinned(cfg: util.PackageConfig) -> str | None:
    """The exact version setup.toml itself names, or None. A tag without a number, `nightly`, is a
    name that moves."""
    if (tag := cfg.get("tag")) and re.search(r"\d", tag):
        return tag
    package = cfg.get("package", "")
    if cfg.get("method") == util.PackageMethod.UV_TOOL and "==" in package:
        return package.partition("==")[2]
    return None


def has_version(cfg: util.PackageConfig) -> bool:
    """Whether a section installs something with a version, rather than a file from this repo."""
    return cfg.get("method") in _VERSIONED and not cfg.get("editable")


def unlockable(cfg: util.PackageConfig) -> str | None:
    """Why setup.lock can't hold this package, or None where it can."""
    if cfg.get("self_updates"):
        return "it updates itself"
    if reason := _NEVER.get(cast(util.PackageMethod, cfg.get("method"))):
        return reason
    if pinned(cfg):
        return "setup.toml names the version, so a release of this repo moves it"
    if "tag" in cfg:
        return f"the release called {cfg['tag']} is replaced by its publisher"
    if not util.takes_a_version(cfg):
        return "its address always serves the newest"
    return None


# ---------------------------------------------------------------------------
# Looking up
# ---------------------------------------------------------------------------


def _output(command: list[str] | str, stdin: str | None = None) -> str:
    try:
        done = subprocess.run(
            command,
            shell=isinstance(command, str),
            input=stdin or "",
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=_SECONDS,
            # uv reads the pyproject.toml of the directory it runs in.
            cwd=Path.home(),
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise LookupFailed(str(error)) from None
    if done.returncode:
        raise LookupFailed((done.stderr.strip() or f"exit code {done.returncode}").splitlines()[-1])
    return done.stdout.strip()


def _json(url: str) -> object:
    try:
        return util.parse_json(_output(["curl", "-fsSL", "--retry", "2", url]))
    except json.JSONDecodeError:
        raise LookupFailed(f"no JSON at {url}") from None


def _uv_tool(name: str, cfg: util.PackageConfig, platform: util.Platform) -> str:
    package = cfg.get("package", name)
    if source := versions.git_source(package):
        listed = _output(["git", "ls-remote", source[0], source[1] or "HEAD"])
        if not listed:
            raise LookupFailed(f"{source[0]} has no {source[1]}")
        return listed.split()[0]
    # uv itself rather than PyPI's JSON: it knows this machine's index, and it leaves out a release that
    # does not run on the Python the tool gets.
    python = cfg.get("python") or util.load_config().get("settings", {}).get("uv_python_default", "3.14")
    flags = ["--no-deps", "--no-header", "--no-annotate", "-q", "--python-version", python]
    command = ["uv", "--color", "never", "pip", "compile", "-", *flags, "--python-platform", platform.value]
    return _output(command, stdin=util.distribution(package)).partition("==")[2].split()[0]


def _github_release(cfg: util.PackageConfig) -> str:
    address = f"https://github.com/{cfg.get('repo')}/releases/latest"
    final = _output(["curl", "-fsSLI", "--retry", "3", "-o", os.devnull, "-w", "%{url_effective}", address])
    version = apt.tag_from_release_url(final)
    if version is None:
        raise LookupFailed(f"no release at {address}")
    return version


def _scoop(cfg: util.PackageConfig) -> str:
    bucket, _, app = cfg.get("package", "").partition("/")
    if bucket not in _BUCKETS:
        raise LookupFailed(f"no address known for the Scoop bucket {bucket}")
    for folder in ("bucket/", ""):
        try:
            data = _json(f"https://raw.githubusercontent.com/{_BUCKETS[bucket]}/master/{folder}{app}.json")
        except LookupFailed:
            continue
        return str(cast(dict[str, object], data).get("version", ""))
    raise LookupFailed(f"{app} is not in the Scoop bucket {bucket}")


def _node() -> str:
    releases = cast(list[dict[str, object]], _json("https://nodejs.org/dist/index.json"))
    found = next((str(r["version"]) for r in releases if r.get("lts")), None)
    if found is None:
        raise LookupFailed("nodejs.org names no LTS release")
    return found.removeprefix("v")


def npm_global(package: str) -> str:
    return str(cast(dict[str, object], _json(f"https://registry.npmjs.org/{package}/latest")).get("version", ""))


def version(name: str, cfg: util.PackageConfig, platform: util.Platform | None = None) -> str:
    """The newest version upstream has of a package a lock can hold, in the form the lock keeps it."""
    method = cfg.get("method")
    if name == versions.NODE:
        found = _node()
    elif method == util.PackageMethod.UV_TOOL:
        found = _uv_tool(name, cfg, platform or util.current_platform())
    elif method == util.PackageMethod.DEB_GITHUB:
        found = _github_release(cfg)
    elif method == util.PackageMethod.SCOOP:
        found = _scoop(cfg)
    elif command := cfg.get("version_cmd"):
        found = _output(command)
    elif address := cfg.get("version_url"):
        found = (_output(["curl", "-fsSL", address]).splitlines() or [""])[0]
    else:
        raise LookupFailed("setup.toml has no version_cmd or version_url for it")
    # It goes into a file and then into a command line.
    if not util.is_version(found):
        raise LookupFailed(f"{found!r} is not a version")
    return found


def skill_sources() -> dict[str, tuple[str, str]]:
    """APM's source -> (its address, the commit installed here), from APM's own lock."""
    where = apm_skills.layout().lock
    if not where.is_file():
        return {}
    text = where.read_text(encoding="utf-8")
    out: dict[str, tuple[str, str]] = {}
    for item in re.split(r"(?m)^- (?=repo_url:)", text)[1:]:
        fields = dict(cast(list[tuple[str, str]], re.findall(r"(?m)^(?:  )?(\w+): (\S+)\s*$", item)))
        if commit := fields.get("resolved_commit"):
            address = f"https://{fields.get('host', 'github.com')}/{fields['repo_url']}"
            out[fields.get("materialization_repo_url", fields["repo_url"])] = (address, commit)
    return out


def head(address: str) -> str:
    return _output(["git", "ls-remote", address, "HEAD"]).partition("\t")[0]


def ask_all(questions: Mapping[str, Callable[[], str]]) -> dict[str, str | LookupFailed]:
    """Every answer, or why there is none, asked a few at a time: each is one web request."""

    def ask(question: Callable[[], str]) -> str | LookupFailed:
        try:
            return question()
        except LookupFailed as error:
            return error

    with ThreadPoolExecutor(_AT_ONCE) as pool:
        return dict(zip(questions, pool.map(ask, questions.values()), strict=True))
