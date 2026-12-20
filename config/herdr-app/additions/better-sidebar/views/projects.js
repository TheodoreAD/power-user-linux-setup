// Which project each space belongs to. Logic only, with no Herdr imports, so it can be tested
// outside the app (tests/unit/test_herdr_projects.py). Every function takes the stored state and
// returns it unchanged (the same object) or a new one.
//
// The state, kept in Herdr's shared values:
//   projects: [{ id, name }]                      the ones somebody made, in that order
//   assigned: [{ space, machine, folder, project }]  a space outside the default project
//   folded:   [project id]
//
// A space is found by its id, else by its machine and folder: Restore recreates a space lost at a
// reboot under a new id. An entry stays when its space closes, so a new space in that folder joins
// the same project.

export const DEFAULT = { id: "main", name: "Main" };

const sameFolder = (entry, space) =>
  Boolean(space.folder) && entry.folder === space.folder && entry.machine === (space.machine ?? null);
const list_ = (value) => (Array.isArray(value) ? value : []);

export function read(value) {
  const projects = list_(value?.projects).filter((p) => p?.id && p.name && p.id !== DEFAULT.id);
  const ids = new Set(projects.map((p) => p.id));
  return {
    projects,
    assigned: list_(value?.assigned).filter((a) => a?.space && ids.has(a.project)),
    folded: list_(value?.folded).filter((id) => id === DEFAULT.id || ids.has(id)),
  };
}

// Every project, the default first.
export const list = (state) => [DEFAULT, ...state.projects];

// Why a name can't be used, or "" when it can. `self` is the project being renamed, whose own name
// is free to it.
export function nameProblem(state, name, self = null) {
  const wanted = name.trim().toLowerCase();
  if (!wanted) return "Type a name.";
  return list(state).some((p) => p.id !== self && p.name.toLowerCase() === wanted) ? "That project exists." : "";
}

export function rename(state, id, name) {
  if (!state.projects.some((p) => p.id === id) || nameProblem(state, name, id)) return state;
  return { ...state, projects: state.projects.map((p) => (p.id === id ? { id, name: name.trim() } : p)) };
}

export function add(state, name, id) {
  if (nameProblem(state, name)) return state;
  return { ...state, projects: [...state.projects, { id, name: name.trim() }] };
}

// Its spaces fall back to the default project; nothing else is touched.
export function remove(state, id) {
  if (!state.projects.some((p) => p.id === id)) return state;
  return {
    projects: state.projects.filter((p) => p.id !== id),
    assigned: state.assigned.filter((a) => a.project !== id),
    folded: state.folded.filter((f) => f !== id),
  };
}

export const projectOf = (state, spaceId) => state.assigned.find((a) => a.space === spaceId)?.project ?? DEFAULT.id;

export function toggle(state, id) {
  return state.folded.includes(id) ? unfold(state, id) : { ...state, folded: [...state.folded, id] };
}

export function unfold(state, id) {
  return state.folded.includes(id) ? { ...state, folded: state.folded.filter((f) => f !== id) } : state;
}

// Moves a space, given as { id, machine, folder }. `open` is the ids of every open space: an entry
// left by a closed space in the same folder would otherwise pull the next one there.
export function assign(state, space, project, open) {
  if (!list(state).some((p) => p.id === project)) return state;
  const live = new Set(open);
  const assigned = state.assigned.filter((a) => a.space !== space.id && (live.has(a.space) || !sameFolder(a, space)));
  if (project !== DEFAULT.id)
    assigned.push({ space: space.id, machine: space.machine ?? null, folder: space.folder ?? "", project });
  return { ...state, assigned };
}

// Brings the entries up to date with the open spaces: the folder of a space that moved, and the new
// id of a space that came back in the same folder.
export function reconcile(state, spaces) {
  const open = new Map(spaces.map((s) => [s.id, s]));
  const claimed = new Set(state.assigned.filter((a) => open.has(a.space)).map((a) => a.space));
  let changed = false;
  const assigned = state.assigned.map((entry) => {
    const own = open.get(entry.space);
    if (own) {
      if (!own.folder || entry.folder === own.folder) return entry;
      changed = true;
      return { ...entry, folder: own.folder };
    }
    const found = spaces.find((s) => !claimed.has(s.id) && sameFolder(entry, s));
    if (!found) return entry;
    claimed.add(found.id);
    changed = true;
    return { ...entry, space: found.id };
  });
  return changed ? { ...state, assigned } : state;
}
