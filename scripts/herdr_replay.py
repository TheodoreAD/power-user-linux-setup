#!/usr/bin/env python3
"""Replay the extracted Herdr history as squash-merged pull requests, one per bundle.

One-off scaffolding for the move to its own repository (`plans/2026-12-21-herdr-tsukimori-move-as-pull-requests.md`),
deleted with the move. It writes to the clone it is given and to that clone's GitHub remote, never to this
repository, and rehearsed on two throwaway repositories before the real one.

    herdr_replay.py CLONE EXTRACT --signer 'Co-Authored-By: Name 1.2 <noreply@vendor.example>' [--setup]
    herdr_replay.py CLONE EXTRACT --signer ... --check          # titles and bundle boundaries only; nothing is written

CLONE is a local clone of the destination. EXTRACT is the filtered clone `herdr_extract.py extract` made. The
bundles are the rows of the plan's table: the title and the first commit's hash, which is how the extract's
history is cut into consecutive runs. Each bundle is cherry-picked onto a branch cut from `--base`, described
and sealed with the pr-scribe skill, opened as a pull request and merged by squash, then the next starts from
the merged `--base`.

Two things this learned on the rehearsals, both asserted below: a bundle holding a merged feature branch cannot
always be cherry-picked in order, so its tree is forced to the original's, and that forced tree must keep the
seed files, since the first version deleted them while its own check agreed.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "plans" / "2026-12-21-herdr-tsukimori-move-as-pull-requests.md"
PR_SCRIBE = Path.home() / ".agents" / "skills" / "pr-scribe" / "scripts" / "pr_scribe.py"
MAX_TITLE = 72
MERGE_RETRIES = 6
MERGE_RETRY_SECONDS = 5.0
EXTRACT_REF = "refs/replay/extract-master"
REHEARSAL_SEED = {
    "LICENSE": "MIT License\n\nCopyright (c) 2026 the herdr-tsukimori authors\n\n(a rehearsal stub)\n",
    "README.md": "# herdr-tsukimori (rehearsal)\n\nDevelopment happens on the develop branch.\n",
    ".gitattributes": "* text=auto eol=lf\n",
    ".gitignore": "node_modules/\n",
}


class ReplayError(Exception):
    """What went wrong, said so a person can act on it."""


@dataclass(frozen=True)
class Bundle:
    number: int
    title: str
    first: str


@dataclass(frozen=True)
class Stretch:
    """A bundle laid over the extract's history."""

    bundle: Bundle
    commits: list[str]  # the non-merge commits, oldest first
    end: str  # the last commit of the stretch, a merge included


def run(cwd: Path, *cmd: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    done = subprocess.run(
        list(cmd), cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
    )
    if check and done.returncode:
        raise ReplayError(f"{' '.join(cmd[:4])} failed in {cwd}:\n{done.stdout[-1500:]}\n{done.stderr[-1500:]}")
    return done


def git(cwd: Path, *args: str, check: bool = True) -> str:
    return run(cwd, "git", *args, check=check).stdout


def scribe(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return run(cwd, sys.executable, "-I", str(PR_SCRIBE), *args, check=check)


def read_bundles(plan_text: str) -> list[Bundle]:
    """The table's rows: `| # | Dates | Commits | Title | Where the lines are | First commit |`."""
    bundles: list[Bundle] = []
    for line in plan_text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 6 and cells[0].isdigit() and re.fullmatch(r"`[0-9a-f]{7,40}`", cells[5]):
            bundles.append(Bundle(int(cells[0]), cells[3], cells[5].strip("`")))
    if not bundles or [b.number for b in bundles] != list(range(1, len(bundles) + 1)):
        raise ReplayError("the plan's bundle table is missing, or its rows are not numbered 1..N in order")
    return bundles


def title_problems(bundles: list[Bundle]) -> list[str]:
    return [
        f"bundle {b.number}: the title is {len(b.title)} characters; keep it to {MAX_TITLE}"
        for b in bundles
        if len(b.title) > MAX_TITLE
    ]


def stretches(extract: Path, bundles: list[Bundle]) -> list[Stretch]:
    """Cut the extract's history into the bundles' consecutive runs; a merge ends a run but is never replayed."""
    rows = [line.split("|") for line in git(extract, "log", "--reverse", "--format=%H|%P", "HEAD").splitlines()]
    order = [r[0] for r in rows]
    is_merge = {r[0]: len(r[1].split()) > 1 for r in rows}
    starts: list[int] = []
    for b in bundles:
        found = [i for i, h in enumerate(order) if h.startswith(b.first)]
        if len(found) != 1:
            raise ReplayError(
                f"bundle {b.number}: the first commit {b.first} matches {len(found)} commits of the extract"
            )
        starts.append(found[0])
    if starts != sorted(starts) or starts[0] != 0:
        raise ReplayError("the bundles' first commits are not in history order, or the first is not the root")
    ends = [*starts[1:], len(order)]
    return [
        Stretch(b, [h for h in order[a:z] if not is_merge[h]], order[z - 1])
        for b, a, z in zip(bundles, starts, ends, strict=True)
    ]


def seed_paths(clone: Path, main: str) -> list[str]:
    return [p for p in git(clone, "ls-tree", "-r", "--name-only", f"origin/{main}").splitlines() if p]


def off_target(clone: Path, rev: str, want: str, main: str) -> list[str]:
    """What still differs between a revision and the wanted tree, and which seed files it has lost.

    The seed files are the target's own and the wanted tree does not have them, so a revision that carries them
    is right. A diff cannot see one that is missing from both sides, which is how a forced tree once deleted them
    and still matched, so each seed file is also compared by its own blob."""
    seed = seed_paths(clone, main)
    rows = [r.split("\t", 1) for r in git(clone, "diff", "--name-status", "--no-renames", rev, want).splitlines()]
    left = [f"{status} {path}" for status, path in rows if not (status == "D" and path in seed)]
    for path in seed:
        have = git(clone, "rev-parse", "--verify", "-q", f"{rev}:{path}", check=False).strip()
        if have != git(clone, "rev-parse", f"origin/{main}:{path}").strip():
            left.append(f"seed {path}")
    return left


def make_seed(clone: Path, main: str, base: str, signer: str, seed_dir: Path | None) -> None:
    """The seed commit on `main`, then `base` cut from it. `seed_dir` holds the real files; without it, stubs."""
    files = (
        {
            p.relative_to(seed_dir).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted(seed_dir.rglob("*"))
            if p.is_file()
        }
        if seed_dir
        else REHEARSAL_SEED
    )
    git(clone, "checkout", "-q", "--orphan", main)
    git(clone, "rm", "-rfq", "--ignore-unmatch", ".")
    for name, text in files.items():
        (clone / name).parent.mkdir(parents=True, exist_ok=True)
        (clone / name).write_text(text, encoding="utf-8", newline="\n")
    git(clone, "add", "--", *files)
    git(
        clone,
        "commit",
        "-q",
        "-m",
        f"Seed the repository\n\nThe files a replay needs before its first pull request: {', '.join(files)}.\n\n"
        f"{signer}",
    )
    git(clone, "push", "-q", "-u", "origin", main)
    git(clone, "checkout", "-q", "-b", base)
    git(clone, "push", "-q", "-u", "origin", base)


def apply_stretch(clone: Path, extract: Path, stretch: Stretch, branch: str, base: str, main: str, signer: str) -> bool:
    """Put the stretch's commits on a new branch from `origin/base`; True when the tree had to be forced."""
    git(clone, "checkout", "-q", base)
    git(clone, "reset", "-q", "--hard", f"origin/{base}")
    git(clone, "checkout", "-q", "-B", branch)
    forced = False
    for h in stretch.commits:
        if run(clone, "git", "cherry-pick", "--allow-empty", "--keep-redundant-commits", h, check=False).returncode:
            # A merged feature branch: its commits were made beside the mainline, so a linear replay can clash.
            git(clone, "cherry-pick", "--abort", check=False)
            git(clone, "reset", "-q", "--hard", f"origin/{base}")
            git(clone, "checkout", "-q", "-B", branch)
            for h2 in stretch.commits:
                if run(
                    clone,
                    "git",
                    "cherry-pick",
                    "--allow-empty",
                    "--keep-redundant-commits",
                    "-X",
                    "theirs",
                    h2,
                    check=False,
                ).returncode:
                    # Still clashing (a file one side deleted): keep the message, let the final tree carry the files.
                    git(clone, "cherry-pick", "--abort", check=False)
                    git(clone, "commit", "-q", "--allow-empty", "-C", h2)
            forced = True
            break
    want = git(extract, "rev-parse", f"{stretch.end}^{{tree}}").strip()
    if off_target(clone, "HEAD", want, main):
        git(clone, "read-tree", "-u", "--reset", want)
        for path in seed_paths(clone, main):
            git(clone, "checkout", f"origin/{main}", "--", path)  # the seed files belong to the new repository
        message = (
            "Bring the tree to the end of this stretch of history\n\n"
            "A merged feature branch: its commits were replayed in order, and this one makes the result match "
            "the original merge."
        )
        git(clone, "commit", "-q", "--allow-empty", "-m", f"{message}\n\n{signer}")
        forced = True
    return forced


def largest_file(clone: Path, base: str) -> str:
    best, name = -1, "README.md"
    for line in git(clone, "diff", "--numstat", "--no-renames", f"origin/{base}..HEAD").splitlines():
        added, removed, path = line.split("\t")
        size = (int(added) if added.isdigit() else 0) + (int(removed) if removed.isdigit() else 0)
        if size > best:
            best, name = size, path
    return name


def load_summaries(path: Path) -> dict[int, str]:
    """The hand-written summaries, by bundle number: a short paragraph each, which is what a reviewer reads."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {int(number): text.strip() for number, text in raw.items()}


def replayed_lines(extract: Path, stretch: Stretch) -> str:
    """One line per replayed commit, with its original date. The squash keeps the summary and this list, not the
    commit bodies, so what the history said it did is still there and the reasoning stays in the source repository."""
    rows = [git(extract, "show", "-s", "--format=%as %s", h).strip() for h in stretch.commits]
    return "Commits replayed, with their original dates:\n\n" + "\n".join(f"- {row}" for row in rows)


def fill(text: str, clone: Path, base: str, title: str, signer: str, summary: str | None = None) -> str:
    """Complete a `describe --synthetic` skeleton for replayed history, so the check accepts it.

    `summary` replaces the skeleton's placeholder; without one the title stands in, which is the old behaviour."""
    text = text.replace("<TODO model and version> <noreply@vendor.example>", signer.removeprefix("Co-Authored-By: "))
    text = re.sub(r"<TODO: what changed and why[^>]*>", lambda _m: summary or f"{title}.", text)
    m = re.search(
        r"(<!-- prs:section breaking -->\n## [^\n]*\n\n)(.*?)(<!-- /prs:section breaking -->)", text, re.DOTALL
    )
    if m:
        body = m.group(2)
        floor = re.search(r"Semver impact: \*\*(\w+)\*\*", body)
        ids = re.findall(r"^- `([0-9a-f]{6})` ", body, re.MULTILINE)
        impact = floor.group(1) if floor else "none"
        new = (
            f"Semver impact: **{impact}**\n\nNone. Replayed history: nothing in this development had been released, "
            "so no consumer held these names.\n"
        )
        if ids:
            new += (
                "\nDismissed candidates:\n\n"
                + "\n".join(
                    f"- `{i}` replayed history: the name existed only between two commits, before any release"
                    for i in ids
                )
                + "\n"
            )
        text = text[: m.start(2)] + new + text[m.end(2) :]
    # Plans stay in the old repository, so a `Plan:` trailer would name a file this one does not track, and a
    # `Co-Authored-By:` with a name and no version is refused. The replay signs when none is left.
    m = re.search(
        r"(<!-- prs:section trailers -->\n## [^\n]*\n\n```text\n)(.*?)(```\n<!-- /prs:section trailers -->)",
        text,
        re.DOTALL,
    )
    if m:
        bare = re.compile(r"Co-Authored-By: [A-Za-z]+ <")
        lines = [x for x in m.group(2).splitlines() if x.strip() and not x.startswith("Plan: ") and not bare.match(x)]
        if not any(x.startswith("Co-Authored-By: ") for x in lines):
            lines.append(signer)
        text = text[: m.start(2)] + "\n".join(lines) + "\n" + text[m.end(2) :]
    if "- <TODO: the riskiest file, and why>" in text:
        text = text.replace(
            "- <TODO: the riskiest file, and why>",
            f"- `{largest_file(clone, base)}` — the largest change of this bundle",
        )
    text = re.sub(r"- <TODO: what a reviewer can skip[^>]*>", "- nothing to skip", text)
    text = text.replace("- <TODO: command — result>", "- None")
    return text.replace(
        "- <TODO: what was not run — why, or None>",
        "- Everything: this is replayed history, and no step was rebuilt or tested after the fact",
    )


def publish(clone: Path, stretch: Stretch, base: str, signer: str, work: Path, summary: str | None = None) -> int:
    """Describe, seal, check, open and squash-merge the branch the clone is on; returns the pull request number.

    With a `summary` the description is that paragraph and the list of replayed commits, which a reviewer can read;
    without one it pastes every commit body (`--from-commits`), which made descriptions of 400 lines."""
    title = stretch.bundle.title
    out = work / f"bundle-{stretch.bundle.number:02d}.md"
    describe = ["describe", "--base", base, "--title", title, "--out", str(out), "--synthetic"]
    scribe(clone, *describe, *([] if summary else ["--from-commits"]))
    out.write_text(
        fill(out.read_text(encoding="utf-8"), clone, base, title, signer, summary), encoding="utf-8", newline="\n"
    )
    scribe(clone, "seal", str(out))
    checked = scribe(clone, "check", str(out), check=False)
    if checked.returncode:
        raise ReplayError(
            f"bundle {stretch.bundle.number}: the description failed its check:\n"
            f"{checked.stdout[-1200:]}\n{checked.stderr[-1500:]}"
        )
    number = int(scribe(clone, "open", str(out), "--base", base).stdout.strip().rsplit("/", 1)[-1])
    # GitHub makes `refs/pull/<n>/head` a moment after the pull request exists, and pr-scribe fetches it, so
    # the first merge of a quickly opened pull request can fail on a ref that is about to be there.
    merged = scribe(clone, "merge", str(number), "--wait", "60", check=False)
    for _ in range(MERGE_RETRIES):
        if not merged.returncode or "couldn't find remote ref pull/" not in merged.stderr:
            break
        time.sleep(MERGE_RETRY_SECONDS)
        merged = scribe(clone, "merge", str(number), "--wait", "60", check=False)
    if merged.returncode:
        raise ReplayError(
            f"bundle {stretch.bundle.number}: pull request #{number} did not merge:\n"
            f"{merged.stdout[-800:]}\n{merged.stderr[-1200:]}"
        )
    return number


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-")


def fetch_extract(clone: Path, extract: Path) -> None:
    """Bring the extraction's history into the clone under `EXTRACT_REF`, and none of its tags: the extraction keeps the
    tags of the repository it came from (`vYYYY.MM.DD` promotions), which name nothing here and which the release tasks
    would read as a release of this repository."""
    git(clone, "fetch", "-q", "--no-tags", str(extract), f"HEAD:{EXTRACT_REF}", "--force")


def replay(args: argparse.Namespace) -> int:
    clone, extract = Path(args.clone), Path(args.extract)
    bundles = read_bundles(Path(args.plan).read_text(encoding="utf-8"))
    problems = title_problems(bundles)
    if problems:
        raise ReplayError("\n".join(problems))
    cuts = stretches(extract, bundles)
    summaries = load_summaries(Path(args.summaries)) if args.summaries else {}
    missing = [s.bundle.number for s in cuts if args.summaries and s.bundle.number not in summaries]
    if missing:
        raise ReplayError(f"no summary for bundle(s) {missing}: every bundle needs its own when --summaries is given")
    if args.check:
        for s in cuts:
            print(f"{s.bundle.number:2} {len(s.commits):2} commits, ends {s.end[:7]}: {s.bundle.title}")
        return 0
    if not PR_SCRIBE.exists():
        raise ReplayError(f"the pr-scribe skill is not installed at {PR_SCRIBE}")
    work = clone.parent / f"{clone.name}.replay"
    work.mkdir(exist_ok=True)
    if args.setup:
        make_seed(clone, args.main, args.base, args.signer, Path(args.seed_dir) if args.seed_dir else None)
    fetch_extract(clone, extract)
    for s in cuts[args.first - 1 : args.last]:
        branch = f"replay/{s.bundle.number:02d}-{slug(s.bundle.title)}"
        forced = apply_stretch(clone, extract, s, branch, args.base, args.main, args.signer)
        summary = f"{summaries[s.bundle.number]}\n\n{replayed_lines(extract, s)}" if summaries else None
        number = publish(clone, s, args.base, args.signer, work, summary)
        git(clone, "fetch", "-q", "origin")
        left = off_target(
            clone, f"origin/{args.base}", git(extract, "rev-parse", f"{s.end}^{{tree}}").strip(), args.main
        )
        if left:
            raise ReplayError(
                f"bundle {s.bundle.number}: the merged tree differs from the original beyond the seed files: {left[:3]}"
            )
        note = " (forced)" if forced else ""
        print(f"bundle {s.bundle.number:2}: {len(s.commits):2} commits -> PR #{number}, tree matches{note}")
        time.sleep(args.pause)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("clone", help="a local clone of the destination repository")
    parser.add_argument("extract", help="the filtered clone to replay")
    parser.add_argument(
        "--signer",
        required=True,
        help="the `Co-Authored-By:` line for what the replay writes, model and version included",
    )
    parser.add_argument("--base", default="develop", help="the branch the pull requests merge into")
    parser.add_argument("--main", default="main", help="the branch holding the seed commit")
    parser.add_argument("--setup", action="store_true", help="make the seed commit on --main and cut --base from it")
    parser.add_argument("--seed-dir", help="a folder of the real seed files; without it the rehearsal stubs are used")
    parser.add_argument(
        "--summaries",
        help="a JSON file of one short summary per bundle number; without it every commit body is pasted in",
    )
    parser.add_argument("--plan", default=str(PLAN), help="the Markdown file whose table lists the bundles")
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--last", type=int, default=10_000)
    parser.add_argument(
        "--pause", type=float, default=3.0, help="seconds between pull requests, to stay clear of rate limits"
    )
    parser.add_argument(
        "--check", action="store_true", help="validate titles and boundaries and print them; write nothing"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return replay(args)
    except ReplayError as exc:
        print(f"herdr_replay: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
