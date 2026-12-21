// The Runner (flows/host-type.js) a view hands the flows: work that outlives a call is started on the
// view's own context, and a redraw is asked of it when the work changes something.

/** @import { AsyncContext } from "gpui-kit" */
/** @import { Runner } from "../flows/host-type.js" */

/**
 * @param {AsyncContext} cx the context `init` was given
 * @returns {Runner}
 */
export function createRunner(cx) {
  return {
    spawn: (task) => {
      cx.spawn(async (inner) => {
        await task();
        inner.notify();
      });
    },
    notify: () => {
      cx.notify();
    },
  };
}
