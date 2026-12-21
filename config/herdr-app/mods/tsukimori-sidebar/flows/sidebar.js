// The sidebar's state and what it shows: one object per window, asked by the views. `tick` is the only
// thing that reads the world and starts work (git, PRs, machines); `build` turns what is known into the
// model the views draw, with no side effects, so a view can call it on every draw. Everything that changes
// something (a sort, a fold, a project) goes through a method here, so the views hold no state of their own
// that another view would need.

import { agentSortOf, buildAgentsView, RANK, stampAgentChanges, topMemberStatus } from "../core/agents.js";
import { branchLabel, checkoutKey, liveBranch, spaceFolder } from "../core/checkouts.js";
import { dealColours, fillOf, readColours, washOf } from "../core/colours.js";
import { parseJson } from "../core/json.js";
import { agentOrder, isQuiet, planSpacesTab } from "../core/lists.js";
import { machineGroups } from "../core/machines.js";
import { describeBadge, describeFailure, describeNotice } from "../core/pr-entry.js";
import {
  addProject,
  assignSpace,
  groupByProject,
  readProjects,
  reconcileProjects,
  removeProject,
  renameProject,
  toggleProject,
  unfoldProject,
} from "../core/projects.js";
import { readChanges, sinceOf, sortRows, spaceSortOf, stampChanges } from "../core/sorting.js";
import { liveChildren, parseTerminals } from "../core/terminals.js";
import { nestRows, planMoves, readParents, spaceParents } from "../core/worktrees.js";
import { createForges } from "./forge.js";
import { createGitReader } from "./git.js";
import {
  AGENT_CHANGES_KEY,
  AGENTS_SORT_KEY,
  CHANGES_KEY,
  COLOURS_KEY,
  FOLDED_MACHINES_KEY,
  PARENTS_KEY,
  PROJECTS_KEY,
  SPACES_SORT_KEY,
  UPSTREAM_PROJECTS_KEY,
} from "./keys.js";
import { createMachines } from "./machines.js";
import { createPrRefresher } from "./pr-refresh.js";

/** @import { AgentsView } from "../core/agents.js" */
/** @import { CheckoutInfo } from "../core/checkouts.js" */
/** @import { MachineGroup } from "../core/machines.js" */
/** @import { PrBadge } from "../core/pr-entry.js" */
/** @import { ProjectGroup, ProjectState } from "../core/projects.js" */
/** @import { Settings } from "../core/settings.js" */
/** @import { TabsPlan } from "../core/lists.js" */
/** @import { Changes } from "../core/sorting.js" */
/** @import { Host, HostSpace, Runner } from "./host-type.js" */

/**
 * @typedef {object} SpaceRow one space as the list draws it
 * @property {HostSpace} space
 * @property {number} index the place in Herdr's own order
 * @property {CheckoutInfo | null} git
 * @property {"├─" | "└─" | null} tree
 * @property {number} kids
 * @property {string} name
 * @property {string | null} branch the text beside the name, none for main, master or a repeat of the name
 * @property {number} ahead
 * @property {number} behind
 * @property {string | undefined} fill the space's own colour
 * @property {`#${string}` | null} wash the name's background
 * @property {string | null} status the most urgent state among its tabs
 * @property {PrBadge | null} pr
 * @property {{ text: string, tooltip: string } | null} prFailure
 */

/**
 * @typedef {object} SidebarModel
 * @property {MachineGroup<SpaceRow>[]} machines the rows by machine; this computer's group first
 * @property {{ groups: ProjectGroup<SpaceRow>[], projectOfRow: Record<string, string>, headOfRow: Record<string, string> } | null} projects
 *   this computer's rows cut into projects, null with only Main
 * @property {ReturnType<typeof describeNotice>} notice what to do about PR status, once for the list
 * @property {AgentsView} agents
 * @property {TabsPlan} plan
 * @property {string[]} order the agents' addresses in next-agent's order
 * @property {"manual" | "recent"} spacesSort
 * @property {string} agentsSort
 * @property {ProjectState} projectState
 * @property {string | null} shownTab the tab the focused terminal is in
 * @property {(space: HostSpace) => boolean} quiet
 * @property {Record<string, string>} headOfRow the main space a row is drawn under, by space id
 */

/**
 * @param {Host} host
 * @param {Settings} initial the settings in force until `useSettings` brings the file's
 */
export function createSidebar(host, initial) {
  let settings = initial;
  const git = createGitReader(host, { retryMs: initial.gitRetryMs });
  const prs = createPrRefresher(host, createForges(host));
  const machines = createMachines(host);
  /** @type {Changes} */
  let changes = readChanges(parseJson(host.recall(CHANGES_KEY) ?? ""));
  /** @type {Changes} */
  let agentChanges = readChanges(parseJson(host.recall(AGENT_CHANGES_KEY) ?? ""));
  /** @type {Set<string>} */
  let foldedMachines = new Set(readNames(host.recall(FOLDED_MACHINES_KEY)));
  let projects = readProjects(host.shared(PROJECTS_KEY) ?? host.shared(UPSTREAM_PROJECTS_KEY));
  let pressed = false;
  /** @type {string[] | null} */
  let frozen = null;
  let shortcut = "Ctrl";

  /** @returns {"manual" | "recent"} */
  const spacesSortId = () => spaceSortOf(host.shared(SPACES_SORT_KEY), settings.spacesSort).id;
  /** @returns {string} */
  const agentsSortId = () => agentSortOf(host.shared(AGENTS_SORT_KEY), settings.agentsSort).id;

  /** @param {string | null} text @returns {string[]} */
  function readNames(text) {
    const parsed = parseJson(text ?? "");
    return Array.isArray(parsed) ? parsed.filter((name) => typeof name === "string") : [];
  }

  /** @param {ProjectState} next */
  function setProjects(next) {
    if (next === projects) return;
    projects = next;
    if (!host.checking()) host.setShared(PROJECTS_KEY, projects);
  }

  /**
   * @param {readonly HostSpace[]} spaces
   * @returns {SpaceRow[]} every space, in Herdr's order, described
   */
  function describe(spaces) {
    const panes = host.panes();
    const infos = git.infos();
    const entries = prs.entries();
    const theme = host.theme();
    const colours = readColours(host.shared(COLOURS_KEY));
    const rows = nestRows(spaces.map((space) => ({ space, git: infos[checkoutKey(space, panes)] ?? null })));
    return rows.map((row) => {
      const entry = entries[checkoutKey(row.space, panes)];
      const fill = fillOf(colours[row.space.id], theme);
      let status = topMemberStatus(
        row.space.tabs.flatMap((tab) => (tab.status === null ? [] : [{ status: tab.status }])),
      );
      if (status !== null && (RANK[status] ?? 0) === 0) status = null;
      return {
        ...row,
        name: row.space.name,
        branch: branchLabel(row.git, row.space.name),
        ahead: row.git?.ahead ?? 0,
        behind: row.git?.behind ?? 0,
        fill,
        wash: washOf(fill),
        status,
        pr: entry === undefined || entry.error?.kind === "missing" ? null : describeBadge(entry.prs, shortcut),
        prFailure: describeFailure(entry),
      };
    });
  }

  return {
    /** @returns {Settings} */
    settings: () => settings,
    /** @param {Settings} next what the settings file said, read after the view started */
    useSettings(next) {
      settings = next;
      git.setRetry(next.gitRetryMs);
    },
    /** @returns {ProjectState} */
    projects: () => projects,
    machines,
    /** @returns {ReadonlySet<string>} */
    foldedMachines: () => foldedMachines,

    /**
     * Reads the world and starts what needs starting. Called often, from a timer and from every draw.
     * @param {Runner} runner
     */
    tick(runner) {
      if (host.checking()) return;
      const now = host.now();
      shortcut = host.window()?.platform === "macos" ? "Cmd" : "Ctrl";
      const spaces = host.spaces();
      const panes = host.panes();
      git.tick({ spaces, panes, layouts: host.machines(), foldedMachines, now }, runner);
      if (settings.pullRequests) {
        prs.tick(
          spaces.map((space) => {
            const info = git.infos()[checkoutKey(space, panes)];
            return {
              key: checkoutKey(space, panes),
              machine: space.machine,
              folder: spaceFolder(space, panes),
              branch: info === null || info === undefined ? null : liveBranch(space, panes, git.infos()),
            };
          }),
          runner,
        );
      }
      machines.tick(runner);

      const stamped = stampChanges(changes, spaces, now);
      if (stamped.dirty) {
        changes = stamped.changes;
        host.keep(CHANGES_KEY, JSON.stringify(changes));
      }
      const agents = host.agents();
      const agentStamped = stampAgentChanges(agentChanges, agents, now);
      if (agentStamped.dirty) {
        agentChanges = agentStamped.changes;
        host.keep(AGENT_CHANGES_KEY, JSON.stringify(agentChanges));
      }
      const dealt = dealColours(readColours(host.shared(COLOURS_KEY)), spaces);
      if (dealt.changed) host.setShared(COLOURS_KEY, dealt.colours);

      const rows = describe(spaces);
      const parents = spaceParents(rows.map((row) => ({ id: row.space.id, name: row.name, git: row.git })));
      if (JSON.stringify(parents) !== JSON.stringify(readParents(host.shared(PARENTS_KEY))))
        host.setShared(PARENTS_KEY, parents);
      setProjects(
        reconcileProjects(
          projects,
          spaces.map((space) => ({ id: space.id, machine: space.machine, folder: spaceFolder(space, panes) })),
        ),
      );
    },

    /**
     * @returns {SidebarModel}
     */
    build() {
      const spaces = host.spaces();
      const panes = host.panes();
      const mode = spacesSortId();
      const described = describe(spaces);
      const sorted = sortRows(described, { mode, changes, pressed, frozen });
      frozen = sorted.frozen;
      const infos = git.infos();
      const shown = new Set(spaces.filter((space) => checkoutKey(space, panes) in infos).map((space) => space.id));
      const groups = machineGroups({
        rows: sorted.rows,
        profiles: machines.profiles(),
        layouts: host.machines(),
        repairs: machines.repairs(),
        folded: foldedMachines,
        shown,
        spaces,
      });
      const local = groups.find((group) => group.machine === null)?.rows ?? [];
      const cut = groupByProject(local, projects);
      const parents = readParents(host.shared(PARENTS_KEY));
      const agents = buildAgentsView({
        agents: host.agents(),
        children: liveChildren(parseTerminals(host.terminals())),
        spaces,
        panes,
        sort: agentsSortId(),
        changes: agentChanges,
        parents,
        projects,
      });
      const plan = planSpacesTab(agents);
      // The order the rows are drawn in, which is the order next-agent follows: projects, when there are some.
      const drawn = [
        ...(cut === null ? local : cut.groups.flatMap((group) => group.rows)),
        ...groups.filter((group) => group.machine !== null).flatMap((group) => group.rows),
      ];
      const focus = host.focused();
      return {
        machines: groups,
        projects: cut,
        notice: describeNotice(Object.values(prs.entries())),
        agents,
        plan,
        order: agentOrder(drawn, plan),
        spacesSort: mode,
        agentsSort: agents.byPriority ? "priority" : agentsSortId(),
        projectState: projects,
        shownTab: focus?.tab ?? null,
        quiet: (space) => isQuiet(space, plan, focus?.tab),
        headOfRow: cut?.headOfRow ?? {},
      };
    },

    // ---- what a person changes

    /** @param {string} id @returns {void} */
    setSpacesSort(id) {
      host.setShared(SPACES_SORT_KEY, spaceSortOf(id, settings.spacesSort).id);
    },
    /** @param {string} id @returns {void} */
    setAgentsSort(id) {
      host.setShared(AGENTS_SORT_KEY, agentSortOf(id, settings.agentsSort).id);
    },
    /** @param {boolean} value whether a row is held down: the order then stands still */
    press(value) {
      pressed = value;
      if (!value) frozen = null;
    },
    /** @param {string | null} name a machine; null is this computer */
    toggleMachine(name) {
      if (name === null) return;
      const next = new Set(foldedMachines);
      if (!next.delete(name)) next.add(name);
      foldedMachines = next;
      host.keep(FOLDED_MACHINES_KEY, JSON.stringify([...next]));
    },
    /** @param {string} id */
    toggleProject(id) {
      setProjects(toggleProject(projects, id));
    },
    /** @param {string} name @returns {boolean} whether it was added */
    addProject(name) {
      const next = addProject(projects, name, `p${host.now().toString(36)}`);
      const added = next !== projects;
      setProjects(next);
      return added;
    },
    /** @param {string} id @param {string} name */
    renameProject(id, name) {
      setProjects(renameProject(projects, id, name));
    },
    /** @param {string} id */
    removeProject(id) {
      setProjects(removeProject(projects, id));
    },
    /**
     * Moves a space into a project, and opens the project so the move can be seen.
     * @param {HostSpace} space
     * @param {string} project
     */
    moveToProject(space, project) {
      const open = host.spaces().map((one) => one.id);
      const identity = { id: space.id, machine: space.machine, folder: spaceFolder(space, host.panes()) };
      setProjects(unfoldProject(assignSpace(projects, identity, project, open), project));
    },
    /**
     * Makes Herdr's own order the list's, so the number keys pick the space a row shows.
     * @param {readonly string[]} target the space ids in the order the list shows
     */
    followOrder(target) {
      for (const move of planMoves(
        host.spaces().map((space) => space.id),
        target,
      ))
        host.run("space.move", move);
    },
    /**
     * @param {readonly string[]} addresses
     * @returns {void} gives next-agent the order the lists draw
     */
    publishOrder(addresses) {
      host.setAgentOrder([...addresses]);
    },
    /** @param {string} address @returns {number | undefined} when the agent last changed state, epoch ms */
    agentSince: (address) => agentChanges[address]?.at,
    /** @param {string} id a space to show */
    select(id) {
      host.run("space.select", { id });
    },
    /** @param {HostSpace} space @returns {number} when something last changed in it */
    sinceOf: (space) => sinceOf(space, changes),
  };
}
