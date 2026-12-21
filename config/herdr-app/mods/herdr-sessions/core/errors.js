// The one root error of this mod, and the few leaves a caller has to tell apart. Every class forwards
// `options`, because that is how `cause` survives a rethrow.

export class HerdrSessionsError extends Error {
  /**
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(message, options) {
    super(message, options);
    this.name = "HerdrSessionsError";
  }
}

/** Herdr, `hc`, `herdr-app` or a program this mod ran answered with a failure, or could not be run. */
export class HostError extends HerdrSessionsError {
  /**
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(message, options) {
    super(message, options);
    this.name = "HostError";
  }
}

/** Something this mod stored, or was handed, is not what it can use: an unreadable snapshot, a line too long. */
export class DataError extends HerdrSessionsError {
  /**
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(message, options) {
    super(message, options);
    this.name = "DataError";
  }
}

/** The mod's settings file holds something it cannot use. */
export class ConfigurationError extends HerdrSessionsError {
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
