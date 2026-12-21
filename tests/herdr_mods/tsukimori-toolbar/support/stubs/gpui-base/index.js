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
