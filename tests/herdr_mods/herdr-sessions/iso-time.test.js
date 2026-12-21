// The ISO 8601 reading and writing the mod does itself (the mod engine has no Intl, and `Date.parse` of
// non-ISO text differs between engines). The answers are written out by hand, not computed by the
// code under test: 2000-02-29 and 2024-02-29 are leap days, 1900 and 2100 are not.
import assert from "node:assert/strict";
import test from "node:test";
import {
  asMilliseconds,
  formatIso,
  formatStamp,
  parseIsoInstant,
} from "../../../config/herdr-app/mods/herdr-sessions/shared/iso-time.js";

/** @type {[string, number][]} */
const KNOWN = [
  ["1970-01-01T00:00:00Z", 0],
  ["2000-02-29T12:00:00Z", 951_825_600_000],
  ["2024-02-29T00:00:00Z", 1_709_164_800_000],
  ["1900-03-01T00:00:00Z", -2_203_891_200_000],
  ["2100-03-01T00:00:00Z", 4_107_542_400_000],
  ["2026-12-21T02:05:06Z", 1_797_818_706_000],
  ["2026-12-21T04:05:06+02:00", 1_797_818_706_000],
  ["2026-06-01T12:00:00+05:30", 1_780_295_400_000],
  ["2026-03-08T05:30:00-0800", 1_772_976_600_000],
  ["2026-06-01T12:00:00.123456Z", 1_780_315_200_123],
  ["1969-12-31T23:59:59.999Z", -1],
];

for (const [text, ms] of KNOWN) {
  test(`${text} is ${ms}`, () => {
    assert.equal(parseIsoInstant(text), ms);
  });
}

test("an offset names the same instant as the UTC form", () => {
  assert.equal(parseIsoInstant("2026-12-21T04:05:06+02:00"), parseIsoInstant("2026-12-21T02:05:06Z"));
  assert.equal(parseIsoInstant("2026-12-21T23:30:00-05:00"), parseIsoInstant("2026-12-22T04:30:00Z"));
});

for (const text of [
  "2026-12-21T04:05:06", // no offset: it would name a different instant in every zone
  "2026-02-29T00:00:00Z", // not a leap year
  "1900-02-29T00:00:00Z", // divisible by 100 and not by 400
  "2026-13-01T00:00:00Z",
  "2026-12-32T00:00:00Z",
  "2026-12-21T24:00:00Z",
  "2026-12-21T04:60:00Z",
  "2026-12-21T04:05:60Z",
  "2026-12-21T04:05:06+24:00",
  "yesterday",
  "",
]) {
  test(`${JSON.stringify(text)} is refused`, () => {
    assert.throws(() => parseIsoInstant(text), RangeError);
  });
}

test("writing a time and reading it back gives the second it was", () => {
  for (const [instant, offset] of [
    [1_797_818_706_000, 120],
    [1_797_818_706_000, -330],
    [951_825_600_000, 0],
    [-1000, 60],
  ]) {
    const text = formatIso(instant ?? 0, offset ?? 0);
    assert.equal(parseIsoInstant(text), instant);
  }
});

test("the written forms", () => {
  assert.equal(formatIso(1_797_818_706_000, 120), "2026-12-21T04:05:06+02:00");
  assert.equal(formatIso(1_797_818_706_000, -330), "2026-12-20T20:35:06-05:30");
  assert.equal(formatIso(1_797_818_706_999, 0), "2026-12-21T02:05:06+00:00");
  assert.equal(formatStamp(1_797_818_706_000, 120), "20261221T040506");
  assert.equal(formatStamp(951_825_600_000, 0), "20000229T120000");
});

test("a number is milliseconds from the year 1973 on and seconds before that", () => {
  assert.equal(asMilliseconds(1_797_818_706), 1_797_818_706_000);
  assert.equal(asMilliseconds(1_797_818_706_000), 1_797_818_706_000);
  assert.equal(asMilliseconds(1_797_818_706.5), 1_797_818_706_500);
});
