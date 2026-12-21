// Cases for projects: the stored state, naming, moving a space, following it across a restart, and
// cutting the list into projects. Several restate the old patch's own tests. No Node imports.

/** @import { GoldenCase } from "../../golden-runner.js" */

const NONE = { projects: [], assigned: [], folded: [] };
const WORK = { projects: [{ id: "p1", name: "Work" }], assigned: [], folded: [] };
const row = (/** @type {string} */ id, /** @type {string | null} */ tree = null) => ({ space: { id }, tree });

/** @type {GoldenCase[]} */
export const cases = [
  {
    name: "damaged state is read as far as it is well formed",
    fn: "readProjects",
    args: [
      {
        projects: [{ id: "main", name: "x" }, { id: "p1", name: "Work" }, { id: "", name: "e" }, { id: "p2" }, "junk"],
        assigned: [{ space: "s1", machine: "vps", folder: "/a", project: "p1" }, { space: "s2", project: "nope" }, { project: "p1" }],
        folded: ["p1", "ghost", "main"],
      },
    ],
    expect: { projects: [{ id: "p1", name: "Work" }], assigned: [{ space: "s1", machine: "vps", folder: "/a", project: "p1" }], folded: ["p1", "main"] },
  },
  { name: "nothing saved is no projects", fn: "readProjects", args: [null], expect: NONE },
  { name: "a name must be typed", fn: "nameProblem", args: [WORK, "   ", null], expect: "Type a name." },
  { name: "a name in use is refused, whatever its case", fn: "nameProblem", args: [WORK, "  work ", null], expect: "That project exists." },
  { name: "Main is a name in use", fn: "nameProblem", args: [WORK, "main", null], expect: "That project exists." },
  { name: "a project may keep its own name when it is renamed", fn: "nameProblem", args: [WORK, "work", "p1"], expect: "" },
  { name: "a new name is fine", fn: "nameProblem", args: [WORK, "Play", null], expect: "" },
  { name: "renaming trims the name", fn: "renameProject", args: [WORK, "p1", "  Play "], expect: { ...WORK, projects: [{ id: "p1", name: "Play" }] } },
  { name: "renaming to a name in use changes nothing", fn: "renameProject", args: [{ ...WORK, projects: [...WORK.projects, { id: "p2", name: "Play" }] }, "p1", "play"], expect: { ...WORK, projects: [{ id: "p1", name: "Work" }, { id: "p2", name: "Play" }] } },
  { name: "adding a project appends it", fn: "addProject", args: [WORK, "Play", "p2"], expect: { ...WORK, projects: [{ id: "p1", name: "Work" }, { id: "p2", name: "Play" }] } },
  { name: "adding a name in use changes nothing", fn: "addProject", args: [WORK, "work", "p2"], expect: WORK },
  {
    name: "removing a project sends its spaces back to Main and closes nothing else",
    fn: "removeProject",
    args: [{ projects: [{ id: "p1", name: "Work" }, { id: "p2", name: "Play" }], assigned: [{ space: "a", machine: null, folder: "/x", project: "p1" }, { space: "b", machine: null, folder: "/y", project: "p2" }], folded: ["p1", "p2"] }, "p1"],
    expect: { projects: [{ id: "p2", name: "Play" }], assigned: [{ space: "b", machine: null, folder: "/y", project: "p2" }], folded: ["p2"] },
  },
  { name: "removing a project that is not there changes nothing", fn: "removeProject", args: [WORK, "ghost"], expect: WORK },
  { name: "a space with no entry is in Main", fn: "projectOf", args: [WORK, "a"], expect: "main" },
  { name: "an assigned space is in its project", fn: "projectOf", args: [{ ...WORK, assigned: [{ space: "a", machine: null, folder: "/x", project: "p1" }] }, "a"], expect: "p1" },
  { name: "a click folds an open project", fn: "toggleProject", args: [WORK, "p1"], expect: { ...WORK, folded: ["p1"] } },
  { name: "and opens a folded one", fn: "toggleProject", args: [{ ...WORK, folded: ["p1"] }, "p1"], expect: WORK },
  { name: "dropping a space on a project assigns it, with its machine and folder", fn: "assignSpace", args: [WORK, { id: "a", machine: null, folder: "/x" }, "p1", ["a"]], expect: { ...WORK, assigned: [{ space: "a", machine: null, folder: "/x", project: "p1" }] } },
  { name: "dropping it on Main removes its entry", fn: "assignSpace", args: [{ ...WORK, assigned: [{ space: "a", machine: null, folder: "/x", project: "p1" }] }, { id: "a", machine: null, folder: "/x" }, "main", ["a"]], expect: WORK },
  { name: "an unknown project changes nothing", fn: "assignSpace", args: [WORK, { id: "a", machine: null, folder: "/x" }, "ghost", ["a"]], expect: WORK },
  {
    name: "the entry of a closed space in the same folder does not pull the next one in",
    fn: "assignSpace",
    args: [{ ...WORK, assigned: [{ space: "old", machine: null, folder: "/x", project: "p1" }] }, { id: "a", machine: null, folder: "/x" }, "main", ["a"]],
    expect: WORK,
  },
  {
    name: "the entry of a space that is still open in that folder stays",
    fn: "assignSpace",
    args: [{ ...WORK, assigned: [{ space: "old", machine: null, folder: "/x", project: "p1" }] }, { id: "a", machine: null, folder: "/x" }, "main", ["a", "old"]],
    expect: { ...WORK, assigned: [{ space: "old", machine: null, folder: "/x", project: "p1" }] },
  },
  {
    name: "a space that came back in the same folder under a new id keeps its project",
    fn: "reconcileProjects",
    args: [{ ...WORK, assigned: [{ space: "old", machine: null, folder: "/x", project: "p1" }] }, [{ id: "new", machine: null, folder: "/x" }]],
    expect: { ...WORK, assigned: [{ space: "new", machine: null, folder: "/x", project: "p1" }] },
  },
  {
    name: "a space that moved follows its folder",
    fn: "reconcileProjects",
    args: [{ ...WORK, assigned: [{ space: "a", machine: null, folder: "/x", project: "p1" }] }, [{ id: "a", machine: null, folder: "/y" }]],
    expect: { ...WORK, assigned: [{ space: "a", machine: null, folder: "/y", project: "p1" }] },
  },
  { name: "another machine's folder is not the same folder", fn: "reconcileProjects", args: [{ ...WORK, assigned: [{ space: "old", machine: null, folder: "/x", project: "p1" }] }, [{ id: "new", machine: "vps", folder: "/x" }]], expect: { ...WORK, assigned: [{ space: "old", machine: null, folder: "/x", project: "p1" }] } },

  { name: "with only Main there are no headers", fn: "projectGroups", args: [[row("a")], NONE], expect: null },
  {
    name: "rows are cut by project, a worktree going with its main space",
    fn: "projectGroups",
    args: [[row("a"), row("w", "└─"), row("b")], { ...WORK, assigned: [{ space: "a", machine: null, folder: "/x", project: "p1" }] }],
    expect: {
      groups: [
        { id: "main", folded: false, rows: ["b"] },
        { id: "p1", folded: false, rows: ["a", "w"] },
      ],
      projectOfRow: { a: "p1", w: "p1", b: "main" },
      headOfRow: { a: "a", w: "a", b: "b" },
    },
  },
  { name: "a folded project says so, and keeps its rows for the count", fn: "projectGroups", args: [[row("a")], { ...WORK, folded: ["p1"] }], expect: { groups: [{ id: "main", folded: false, rows: ["a"] }, { id: "p1", folded: true, rows: [] }], projectOfRow: { a: "main" }, headOfRow: { a: "a" } } },
];
