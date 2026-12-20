// What Herdr's own types leave loose, said more exactly here: `theme()` is `Record<string, string>`
// but an element's colour methods take a `#rrggbb` string, and `settings()` is `Record<string,
// unknown>` although `zoom` and `dark` are always there. Kept by hand, beside the two files that
// `inv js.pull-types` copies from the app. These are overloads merged into the app's own, so they
// win where they match.
//
// The same goes for `cx.new(Class, props)`: gpui-kit's file writes it `new(...)` unquoted, which
// TypeScript reads as a construct signature, so the method every doc example calls is missing.
export {};

declare module "herdr" {
  export type HexColour = `#${string}`;
  export function theme(): Record<string, HexColour>;
  export function settings(): {
    /** The window's zoom, 1 at 100%. */
    zoom: number;
    /** Whether the appearance is dark. */
    dark: boolean;
    /** The terminal font. */
    font_family?: string;
    [key: string]: unknown;
  };
}

declare module "gpui-kit" {
  interface Context {
    /** Makes a retained nested view; legal from `init`, an event handler or a task, never `render`. */
    "new"(Class: ViewClass, props?: import("gpui-shell").Props): Entity;
  }
}
