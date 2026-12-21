// Copy of shared/errors.js: edit the source, then run `inv herdr.sync-shared`

// The root error of the mods that share this code, and the two leaves a caller has to tell apart. Every
// class forwards `options`, because that is how `cause` survives a rethrow.

export class ModError extends Error {
  /**
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(message, options) {
    super(message, options);
    this.name = "ModError";
  }
}

/** Herdr, `hc`, `herdr-app` or a program a mod ran answered with a failure, or could not be run. */
export class HostError extends ModError {
  /**
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(message, options) {
    super(message, options);
    this.name = "HostError";
  }
}

/** Something a mod stored, or was handed, is not what it can use: an unreadable snapshot, a line too long. */
export class DataError extends ModError {
  /**
   * @param {string} message
   * @param {ErrorOptions} [options]
   */
  constructor(message, options) {
    super(message, options);
    this.name = "DataError";
  }
}
