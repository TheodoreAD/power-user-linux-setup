// The declaration of `views/creature.js`, which is not in the repository: `inv herdr.install-mods` copies
// `config/herdr-app/shared/creature.js` there when it deploys the mod (tasks/herdr.py, `_CREATURE_MODS`),
// so the file the app loads is the one source every mod that draws a spirit shares. This declaration is
// what the type check reads in its place.

import type { Element } from "gpui-kit";

/**
 * @param who an agent's address, so it keeps the same spirit everywhere it shows
 * @param status working, blocked, done or idle
 * @returns the spirit, or null for a status that has none
 */
export function creature(who: string, status: string): Element | null;
