// Which forge a git remote belongs to, from its URL alone. This is the seam: a forge is found here by
// host and then asked for its PRs by an adapter (flows/forge.js), so GitLab through `glab` is one more
// adapter and one more row of FORGE_HOSTS, not a rewrite.

/** @typedef {"github" | "gitlab"} ForgeId */
/** @typedef {Readonly<{ forge: ForgeId, host: string, repository: string }>} Remote what a remote URL names */

/**
 * @param {string} url a git remote URL: https, ssh://, git:// or the `git@host:owner/repo` form
 * @returns {{ host: string, path: string[] } | undefined}
 */
export function parseRemoteUrl(url) {
  const text = url.trim();
  const full = /^(?:https?|ssh|git):\/\/(?:[^@/\s]+@)?([^/:\s]+)(?::\d+)?\/(.+)$/u.exec(text);
  const scp = full === null ? /^(?:[^@/\s]+@)?([^/:\s]+):(?!\/)(.+)$/u.exec(text) : null;
  const match = full ?? scp;
  if (match === null) return undefined;
  const path = (match[2] ?? "")
    .replace(/\/+$/u, "")
    .replace(/\.git$/u, "")
    .split("/");
  if (path.some((part) => !/^[\w.-]+$/u.test(part))) return undefined;
  return { host: (match[1] ?? "").toLowerCase(), path };
}

/**
 * @param {string} host lower case
 * @returns {ForgeId | undefined}
 */
function forgeOfHost(host) {
  if (host === "github.com") return "github";
  if (host === "gitlab.com" || host.startsWith("gitlab.")) return "gitlab";
  return undefined;
}

/**
 * @param {string} url a remote's URL
 * @returns {Remote | undefined} the forge, host and repository, or undefined for a host that is not a known forge
 *   (a private server, a local path). GitHub names a repository by two parts; GitLab may nest groups.
 */
export function detectForge(url) {
  const parsed = parseRemoteUrl(url);
  if (parsed === undefined) return undefined;
  const forge = forgeOfHost(parsed.host);
  if (forge === undefined) return undefined;
  if (forge === "github" && parsed.path.length !== 2) return undefined;
  if (parsed.path.length < 2) return undefined;
  return { forge, host: parsed.host, repository: parsed.path.join("/") };
}
