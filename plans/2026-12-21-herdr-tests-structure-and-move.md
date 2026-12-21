---
status: in-progress
updated: 2026-12-21
---

# Herdr mods: faster tests, integration tests, a cleaner structure, then the move and a review

## Context

The no-shell reader (step 1 of `plans/2026-12-21-herdr-no-shell-launches.md`) is pushed (`f9ce37c`,
`46b943e`). Four requests came in while it was being built. The order the user gave:

1. **The test framework, made efficient** — the user, 2026-12-21: "look into the test framework and
   try to see how we can make it more efficient like we did with the python one for ataraxia and the
   learnings in repo tasks". Done **before** the move and the review.
2. **Integration tests** — "if the tests are fast, perhaps some integration tests would be good,
   since you've been doing a lot of manual stuff".
3. **The structure** — "review if the way we have modularized the code for this whole effort makes
   sense now that we have it all working, and adjust whatever you need to make it more decoupled and
   easy to test".
4. **The move to the other repo, with all the cherry picks**, then **a code review on high with
   Claude**, "so we get even more lessons learned for our skill(s)".
5. **A security audit** — "look into how we can add a security audit for this stuff to make it more
   credible to users and if we could use snyk for free or other reputable tools on our ci, since the
   new repo will also be public".
6. **The standard for all of it** — "ideally we want a strong integration and unit test set, with
   the least amount of mocking possible." Where it bites today: the in-memory fake Host
   (`tests/herdr_mods/support/memory-files.js`) re-implements what `hc file read` and the filesystem
   do, so it can drift from the real thing. The direction is a Host over a real temporary folder
   (what `tests/herdr_panel/session-host.mjs` already is for the headless run), and a real `hc` for
   the integration tier, skipped where it is not installed. A fake stays only where the real thing
   cannot be had in a test (the app's engine, the clock), and each one is checked against the real
   thing by a test, so it cannot drift silently.
7. Earlier and still standing: "try to deduplicate code as much as possible so our tests stay lean
   as well", and the rest of the no-shell plan (steps 2 to 5).

## What was measured (2026-12-21, Windows, 20 logical cores)

- `node --test tests/herdr_mods/`: **4.6 s** at the default concurrency, 12.0 s with
  `--test-concurrency=1`. The three slow files are `tsukimori-sidebar/views.test.js` (3.1 s),
  `tsukimori-toolbar/views.test.js` (2.5 s) and `session-panel/quickjs.test.js` (2.4 s), which start
  an engine. The other 23 files take 0.13 to 0.7 s each, mostly process start.
- The gate, `inv quality.precommit`, took about 55 s. `quality.js-check` is 4.9 s, lint 0.6 s,
  format 0.7 s. The Python suite reaches the JavaScript through one test,
  `tests/unit/test_herdr_mods.py`, which runs `node --test` over every file and reports as one test.
- So the JavaScript tests are not the slow part; the Python suite and the rest of the gate are.
- The Python suite, serial: **77 s** for 1050 tests. `test_js.py` re-ran the JavaScript gate for
  14.8 s (a step of the gate already), `test_herdr_mods.py` 5.1 s, and eight `install_mods` tests
  about 3 s each: each copies about 800 files into `tmp_path`, 1.4 ms per file open on this
  filesystem (cProfile: 2.4 of 3.5 s in `_io.open`).
- **Done:** `pytest-xdist` added to the dev group (repo-tasks then runs the unit tier
  `-n auto
  --dist worksteal` by itself), and the duplicate gate test removed. Unit tier **77 s to
  17 s**; the whole gate about **55 s to 31 s**, same tests.
- Not done, and why: the `install_mods` copies could be made cheaper (fewer files per test, one copy
  shared read-only), but at 17 s on 20 workers the gain is small and each test would share state.

## What the Python side learned that applies (agent-skills `python-testing-conventions-taudelta`,

`references/selecting-and-limiting-test-runs.md`, and repo-tasks `contributing/related-tests.md`)

- Select by what a change reaches (the import graph), fall back to everything for what cannot be
  placed, and keep the **whole** gate for the push. A selection that silently misses is worse than
  one that over-selects.
- Keep a list of the heavy files, found with durations rather than guessed.
- Make slow tests small so workers can share them; a worker count comes from the machine.

## Open questions, to settle by measuring, not assuming

- Is a related-tests selector for JavaScript worth it at 4.6 s? Probably not for `node --test`;
  maybe for the Python suite that wraps it. Measure `pytest` first (started, output in the session).
- Which integration tests replace what was done by hand: deploy into a scratch app home and run
  `herdr-app check`, read a real transcript through the same Host as the app, the `hc file read`
  answers against the shapes `tests/herdr_mods/support/memory-files.js` models. `tests/herdr_panel/`
  (headless harness, `inv herdr.outline`) is the start of this.

## Also done in this stretch (2026-12-21)

- **Opening a call was slow** (the user: "whenever i expand a command or file diff, the Reading...
  text shows for a few seconds"). Cause: `callFlow` read the whole transcript from line 1 for every
  click. Fix (`3500eea`): the parse records `call_at` ([line, byte]) per call and a row opens from
  there and stops at its result. On this session's real 36 MB transcript: 150 to 215 ms, two `hc`
  calls, no shells, early, middle or late call. Still whole-file: a background Agent call's report
  (`addReports`) and the parse itself the first time.
- **Herdr is current**: app 0.1.21 has no update to download, core 0.1.23 is up to date (checked
  with `app.check_updates`, `app.download_update`, `app.update_core`).
- Skills updated and re-installed (agent-skills `ae1d6c2`): `hc` stderr contract, which PowerShell,
  positions for opening, fakes checked against the real program, the pytest-to-node:test mapping.
- Still on the machine, not yet moved to native calls: `findTranscript` and the `facts.js` snapshot
  listing start a shell when the store has no kept path; the agent-skills gate takes 121 s serial
  and could take xdist the same way.

## Steps

1. [x] Measure the Python suite's slowest tests and the gate step by step; record the numbers here.
2. [x] Decide what to change in the runner: xdist for pytest (done), nothing for `node --test`.
       Still to do: write the learning into `javascript-testing-conventions-taudelta` (a wrapper
       test that repeats a gate step is waste; node's own runner is parallel already; measure per
       file before adding selection).
3. [~] Integration tier for the mods. Done: `tests/herdr_mods/session-panel/integration.test.js` and
   `support/real-host.js` (real files, real `hc`, the real shell; the fake checked against the real
   `hc`; a 65 MB file; the PowerShell 5.1 pin). It found that a real `hc` prints errors on stderr.
   Still to do: the same for `herdr-sessions`, a deploy-into-a-scratch-app-home test with
   `herdr-app check`, and the headless render (`tests/herdr_panel/`) as a test in the gate.
4. [~] Review the module structure: `shared/` copies, `flows/` against `core/` against `views/`, the
   two Host fakes, the per-mod sync. Adjust where it decouples and simplifies; keep each change its
   own commit with the gate green. Done 2026-12-21: shared architecture rules, one view harness, an
   integration tier folder. The `shared/` copies and the per-mod sync were reviewed and left: a mod
   cannot import outside its folder, and `test_herdr_shared.py` already fails on drift. The two Host
   fakes are not done (see step 5 and the move plan).
5. [x] Finish the no-shell plan (done and descoped in writing, 2026-12-21): poll gating on Herdr's
       agent status, registry match by folder, native `unlink`, the same reader in `herdr-sessions`.
6. [ ] The move to the new repo, with the cherry-picks. Nothing is published until the user has seen
       the name and the personal-details scan.
7. [ ] `/code-review high` of the result; fold the lessons into the `herdr-mods-taudelta` and the
       JavaScript skills.
8. [ ] Security audit: what a public repo of this kind can run for free on CI (dependency and secret
       scanning, static analysis, supply-chain checks), and what is credible to a user who installs
       code that runs in their terminal app. Research, written up in the dev vault.
9. [ ] Close-out: retire this plan and the ones it lands, per plan-conveyor.

## Owed to the skills (found while retiring the Herdr plans, 2026-12-21)

Each is a fact or pitfall that no skill or doc holds yet; put it where it belongs when the skills
are next edited (`herdr-mods-taudelta` unless noted), then delete the line.

- **`line_height`**: a bare number is a multiple of the text size, so pixel-art glyphs drew eight
  rows low; give pixels as `"22px"` (`api-facts.md`).
- **One flat translucent disc for a glow reads as a grey ball**: two nested rings, the inner
  brighter, fading towards the edge (art note, `api-facts.md` or drop).
- **A colour font (COLR), not an ordinary font tinted by `text_color`**, for pixel art on Windows:
  ClearType puts red and blue fringes on every pixel edge. The cost is that state colours are baked
  in for the built-in themes (`api-facts.md`; `docs/herdr.md` has it for this repo).
- **A program that draws its own 24-bit colours ignores a theme**: Claude Code's dark theme on a
  light Herdr theme shows pale bullets and a dark diff block.
- **A wrapper test that runs `node --test` from pytest is replaced by repo-tasks'
  `javascript.test`** (v0.14.0): `javascript-testing-conventions-taudelta`, "Run time", should say
  so, and name the `[javascript] test-dirs` key.
- **`javascript.test` names the slowest files**: the first run of it here showed
  `integration.test.js` at 14.5 s of a 15 s suite, which is the signal to move a file into the
  integration tier.
