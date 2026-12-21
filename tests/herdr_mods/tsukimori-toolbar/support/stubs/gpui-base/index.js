// A stand-in for Herdr's `gpui-base` module: see ../gpui-kit/index.js.
import { element } from "../gpui-kit/index.js";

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
