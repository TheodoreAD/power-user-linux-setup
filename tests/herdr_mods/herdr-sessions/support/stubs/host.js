// Takes the place of herdr-sessions' own host.js, which imports what only Herdr's runtime has (an `exists`
// in fs/promises). The test gives the view its commands itself, so nothing may make a host.

export function createHost() {
  throw new Error("the view made a host");
}
