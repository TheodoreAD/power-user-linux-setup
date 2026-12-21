// A folder made and files removed, over a real temporary folder with Node's own `fs/promises`, which has
// the names and the answers Herdr's engine has for what flows/file-actions.js uses. Nothing here is faked
// but `exists`, which Node does not have and Herdr does.
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { mkdir, stat, unlink } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { createFileActions } from "../../../config/herdr-app/mods/herdr-sessions/flows/file-actions.js";
import { HostError } from "../../../config/herdr-app/mods/herdr-sessions/shared/errors.js";

const exists = (/** @type {string} */ path) =>
  stat(path).then(
    () => true,
    () => false,
  );

/** @param {import("node:test").TestContext} t */
function world(t) {
  const root = mkdtempSync(join(tmpdir(), "file-actions-")).replaceAll("\\", "/");
  t.after(() => rmSync(root, { recursive: true, force: true }));
  return { root, actions: createFileActions({ mkdir, unlink, exists }) };
}

test("a folder is made with its parents, and one that exists is left alone", async (t) => {
  const { root, actions } = world(t);

  await actions.makeDir(`${root}/a/b/c`);
  writeFileSync(`${root}/a/b/c/keep.txt`, "kept");
  await actions.makeDir(`${root}/a/b/c`);

  assert.ok(await exists(`${root}/a/b/c/keep.txt`));
});

test("a folder that cannot be made is a host error naming it, with the cause", async (t) => {
  const { root, actions } = world(t);
  writeFileSync(`${root}/file`, "x");

  await assert.rejects(actions.makeDir(`${root}/file/inside`), (error) => {
    assert.ok(error instanceof HostError);
    assert.match(error.message, /making .*file\/inside/u);
    assert.ok(error.cause instanceof Error);
    return true;
  });
});

test("files are removed, and one that is already gone is not an error", async (t) => {
  const { root, actions } = world(t);
  writeFileSync(`${root}/a`, "1");
  writeFileSync(`${root}/b`, "2");

  await actions.removeFiles([`${root}/a`, `${root}/never-there`, `${root}/b`]);

  assert.equal(await exists(`${root}/a`), false);
  assert.equal(await exists(`${root}/b`), false);
});

test("removing no files does nothing", async (t) => {
  const { actions } = world(t);

  await actions.removeFiles([]);
});

test("one file that cannot be removed does not stop the rest, and is the error afterwards", async (t) => {
  const { root, actions } = world(t);
  mkdirSync(`${root}/folder`); // unlink refuses a folder, on every OS
  writeFileSync(`${root}/after`, "x");

  await assert.rejects(actions.removeFiles([`${root}/folder`, `${root}/after`]), /removing .*folder/u);

  assert.equal(await exists(`${root}/after`), false);
  assert.ok(await exists(`${root}/folder`));
});