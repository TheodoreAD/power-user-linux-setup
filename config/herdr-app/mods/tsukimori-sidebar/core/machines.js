// Remote machines in the spaces list: which groups there are, what each header says and offers, and
// what a group shows while its machine's layout is loading or cannot be read. A machine's name is the
// key of everything; this computer is `null` and has a header only when some other machine exists.

import { isRecord, parseJson, textOrNull } from "./json.js";

/**
 * @typedef {object} MachineProfile one line of `hc machine ls --json`
 * @property {string} name
 * @property {string | null} state "connected", "needs_login", "unreachable", ...
 * @property {string | null} why
 * @property {string | null} via
 * @property {string | null} target
 * @property {string | null} session
 * @property {boolean} temporary
 * @property {boolean} stopsAtLogout the core says its agents stop when the connection ends
 */

/** @typedef {{ name: string | null, layout: "loading" | "ready" | "unavailable" }} MachineLayout what Herdr's `machines()` says */

/**
 * @param {string} stdout `hc machine ls --json`
 * @returns {MachineProfile[]} the machines in it that are not temporary; none when it is not what was expected
 */
export function parseMachines(stdout) {
  const parsed = parseJson(stdout);
  const list = isRecord(parsed) && Array.isArray(parsed.machines) ? parsed.machines : [];
  /** @type {MachineProfile[]} */
  const found = [];
  for (const item of list) {
    const profile = profileOf(item);
    if (profile !== undefined && !profile.temporary) found.push(profile);
  }
  return found;
}

/**
 * @param {unknown} item
 * @returns {MachineProfile | undefined} undefined when it is not a machine (no name)
 */
function profileOf(item) {
  if (!isRecord(item) || typeof item.name !== "string" || item.name === "") return undefined;
  return {
    name: item.name,
    state: textOrNull(item.state),
    why: textOrNull(item.why),
    via: textOrNull(item.via),
    target: textOrNull(item.target),
    session: textOrNull(item.session),
    temporary: item.temporary === true,
    stopsAtLogout: item.keeps_running_after_logout === false,
  };
}

/**
 * @param {MachineProfile | undefined} machine
 * @returns {boolean} whether it was rebuilt or replaced: another core now answers at its address
 */
export function isRebuilt(machine) {
  return machine?.state === "unreachable" && /^a different core answers there \("[^"]+"\)$/u.test(machine.why ?? "");
}

/**
 * @param {MachineProfile | undefined} machine
 * @returns {string | null} the command that fixes a machine waiting for a password or a host key
 */
export function loginCommand(machine) {
  return machine?.state === "needs_login" ? `hc machine login ${machine.name}` : null;
}

/**
 * @param {string | null} name
 * @param {readonly MachineLayout[]} layouts
 * @param {readonly MachineProfile[]} profiles
 * @param {readonly { id: string, machine: string | null }[]} spaces
 * @param {ReadonlySet<string>} shown the spaces the list has already drawn: a new one waits a moment for its git
 * @returns {boolean} whether the machine is still loading: its layout says so, or it is connected and has
 *   not answered yet, or one of its spaces has not been drawn yet
 */
export function isLoading(name, layouts, profiles, spaces, shown) {
  const layout = layouts.find((one) => one.name === name)?.layout;
  return (
    layout === "loading" ||
    (layout === undefined && profiles.some((profile) => profile.name === name && profile.state === "connected")) ||
    spaces.some((space) => space.machine === name && !shown.has(space.id))
  );
}

/**
 * @typedef {object} Repair a reconnect in progress, kept across restarts
 * @property {MachineProfile} machine
 * @property {boolean} removed whether the old profile is already gone
 * @property {boolean} busy
 * @property {string | null} error
 */

/**
 * @param {unknown} value saved state
 * @returns {Record<string, Repair>} the repairs in it that are well formed, none of them busy: a restart
 *   ended whatever was running
 */
export function readRepairs(value) {
  if (!isRecord(value)) return {};
  /** @type {Record<string, Repair>} */
  const found = {};
  for (const [name, item] of Object.entries(value)) {
    if (!isRecord(item)) continue;
    const machine = profileOf(item.machine);
    if (machine === undefined || machine.name !== name) continue;
    found[name] = { machine, removed: item.removed === true, busy: false, error: textOrNull(item.error) };
  }
  return found;
}

/**
 * @param {MachineProfile} machine
 * @returns {string[][]} the `hc` calls (each without `--json`) that replace the machine's profile with one
 *   for the core that answers there now: remove, then add again under the same name
 */
export function reconnectCommands(machine) {
  /** @type {string[]} */
  const add = ["machine", "add"];
  if (machine.via !== null) add.push("--via", machine.target ?? "");
  else if (machine.target !== null) add.push(machine.target);
  add.push("--name", machine.name);
  if (machine.session !== null) add.push("--session", machine.session);
  return [["machine", "rm", machine.name], add];
}

/**
 * @typedef {object} MachineHeader
 * @property {string | null} machine null for this computer
 * @property {string} title
 * @property {boolean} connected
 * @property {string | null} stateWord why it is not connected, in words; null when connected, being repaired or asking for a login
 * @property {boolean} rebuilt shows "rebuilt · Connect", or the repair's error
 * @property {string | null} repairError
 * @property {boolean} repairing
 * @property {string | null} loginCommand
 * @property {boolean} stopsAtLogout shows the ⚠
 * @property {boolean} folded
 */

/**
 * @template R
 * @typedef {object} MachineGroup
 * @property {string | null} machine
 * @property {MachineHeader | null} header null when this computer is the only one
 * @property {R[]} rows empty while the group is folded
 * @property {"loading" | "unavailable" | "new-space" | null} placeholder what stands in for the rows when there are none
 */

/**
 * @template R
 * @typedef {object} GroupsInput
 * @property {readonly R[]} rows every row, in order
 * @property {readonly MachineProfile[]} profiles
 * @property {readonly MachineLayout[]} layouts
 * @property {Readonly<Record<string, Repair>>} repairs
 * @property {ReadonlySet<string>} folded names of folded machines
 * @property {ReadonlySet<string>} shown ids of spaces already drawn
 * @property {readonly { id: string, machine: string | null }[]} spaces every space, drawn or not
 */

/**
 * @template {{ space: { id: string, machine: string | null } }} R
 * @param {GroupsInput<R>} input
 * @returns {MachineGroup<R>[]}
 */
export function machineGroups({ rows, profiles, layouts, repairs, folded, shown, spaces }) {
  const remote = [
    ...new Set([
      ...rows.map((row) => row.space.machine).filter((name) => name !== null),
      ...profiles.map((profile) => profile.name),
      ...Object.keys(repairs),
    ]),
  ].sort();
  if (remote.length === 0) {
    const loading = isLoading(null, layouts, profiles, spaces, shown) && rows.length === 0;
    return [{ machine: null, header: null, rows: [...rows], placeholder: loading ? "loading" : null }];
  }
  return [null, ...remote].map(
    /** @returns {MachineGroup<R>} */ (name) => {
      const profile = profiles.find((one) => one.name === name);
      const repair = name === null ? undefined : repairs[name];
      const isFolded = folded.has(name ?? "");
      const mine = rows.filter((row) => (row.space.machine ?? null) === name);
      const connected = name === null || profile?.state === "connected";
      const login = loginCommand(profile);
      const rebuilt = isRebuilt(profile) || repair !== undefined;
      /** @type {MachineHeader} */
      const header = {
        machine: name,
        title: name ?? "This computer",
        connected,
        stateWord: !connected && !rebuilt && login === null ? (profile?.state ?? "asleep").replaceAll("_", " ") : null,
        rebuilt,
        repairError: repair?.error ?? null,
        repairing: repair?.busy === true,
        loginCommand: login,
        stopsAtLogout: profile?.stopsAtLogout === true,
        folded: isFolded,
      };
      if (isFolded) return { machine: name, header, rows: [], placeholder: null };
      if (mine.length > 0) return { machine: name, header, rows: mine, placeholder: null };
      const layout = layouts.find((one) => one.name === name)?.layout;
      /** @type {"loading" | "unavailable" | "new-space"} */
      const placeholder = isLoading(name, layouts, profiles, spaces, shown)
        ? "loading"
        : layout === "unavailable"
          ? "unavailable"
          : "new-space";
      return { machine: name, header, rows: [], placeholder };
    },
  );
}
