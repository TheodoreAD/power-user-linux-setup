// The one root error of this mod, and the leaves a caller has to tell apart. Every class forwards
// `options`, because that is how `cause` survives a rethrow.

export class SidebarError extends Error {
  /**
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(message, options) {
    super(message, options);
    this.name = "SidebarError";
  }
}

/** The mod's settings hold something it cannot use. */
export class ConfigurationError extends SidebarError {
  /**
   * @param {readonly string[]} issues every problem found, so one run reports them all
   * @param {ErrorOptions} [options]
   */
  constructor(issues, options) {
    super(`invalid settings:\n- ${issues.join("\n- ")}`, options);
    this.name = "ConfigurationError";
    this.issues = issues;
  }
}

/** Herdr refused a command, or could not be asked. */
export class HostError extends SidebarError {
  /**
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(message, options) {
    super(message, options);
    this.name = "HostError";
  }
}

/** Git could not be asked (the machine is away, a lock, a timeout), which is not the same as "not a repository". */
export class GitError extends SidebarError {
  /**
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(message, options) {
    super(message, options);
    this.name = "GitError";
  }
}

/** @typedef {"missing" | "unauthenticated" | "failed"} ForgeFailure why a forge's command line could not answer */

/** A forge's command line (`gh`) could not answer; `kind` is what a person can do about it. */
export class ForgeError extends SidebarError {
  /**
   * @param {ForgeFailure} kind
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(kind, message, options) {
    super(message, options);
    this.name = "ForgeError";
    this.kind = kind;
  }
}
