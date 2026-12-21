// What only this mod's settings can get wrong. The root error and the two leaves every mod shares are
// in shared/errors.js.

import { ModError } from "../shared/errors.js";

/** The mod's settings file holds something it cannot use. */
export class ConfigurationError extends ModError {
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
