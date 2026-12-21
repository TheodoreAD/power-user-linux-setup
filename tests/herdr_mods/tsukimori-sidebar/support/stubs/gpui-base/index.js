// A stand-in for Herdr's `gpui-base` module: see support/stubs/gpui-kit/index.js, which every mod shares.
import { element } from "gpui-kit";

export const h_flex = () => element("h_flex");
export const v_flex = () => element("v_flex");

/** A scroll handle that remembers which row it was asked to reveal. */
export const ScrollHandle = {
  new: () => {
    /** @type {number[]} */
    const revealed = [];
    return {
      revealed,
      scroll_to_item: (/** @type {number} */ index) => {
        revealed.push(index);
      },
    };
  },
};

/** A text field's state: its value, and the handlers of its events. */
export const InputState = {
  new: (/** @type {{ placeholder?: string, value?: string } | undefined} */ options) => {
    let text = options?.value ?? "";
    /** @type {Map<string, () => void>} */
    const handlers = new Map();
    return {
      value: () => text,
      set_value: (/** @type {string} */ next) => {
        text = next;
      },
      on: (/** @type {string} */ event, /** @type {() => void} */ handler) => {
        handlers.set(event, handler);
        return true;
      },
      /** For a test: what the person typed, then Enter. */
      type: (/** @type {string} */ next) => {
        text = next;
      },
      submit: () => handlers.get("submit")?.(),
    };
  },
};
export const Input = {
  new: (/** @type {unknown} */ state) => {
    const el = element("input");
    el.node.calls.set("state", [state]);
    return el;
  },
};