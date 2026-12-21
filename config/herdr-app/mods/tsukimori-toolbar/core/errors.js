// The one root error of this mod, and the two leaves a caller has to tell apart. Every class forwards
// `options`, because that is how `cause` survives a rethrow.

export class ToolbarError extends Error {
  /**
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(message, options) {
    super(message, options);
    this.name = "ToolbarError";
  }
}

/** A button's action cannot run: it names a panel that is not in the layout, or something that is not an action. */
export class ActionError extends ToolbarError {
  /**
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(message, options) {
    super(message, options);
    this.name = "ActionError";
  }
}

/** The mod's settings hold something it cannot use. */
export class ConfigurationError extends ToolbarError {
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
export class HostError extends ToolbarError {
  /**
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(message, options) {
    super(message, options);
    this.name = "HostError";
  }
}
