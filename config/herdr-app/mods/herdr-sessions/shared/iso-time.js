// Copy of shared/iso-time.js: edit the source, then run `inv herdr.sync-shared`

// Instants are epoch milliseconds. The one text form that crosses into this mod is the ISO 8601
// timestamp with an offset that Claude Code writes in its transcripts and this mod writes in its
// snapshots, so both directions are written out here, by day arithmetic, with no `Date.parse` (which
// takes different non-ISO text in different engines) and no `Intl` (which Herdr's mod engine lacks).
// A text with no offset is refused: it would name a different instant in every zone.

const ISO =
  /^(\d{4})-(\d{2})-(\d{2})[Tt ](\d{2}):(\d{2})(?::(\d{2})(?:[.,](\d+))?)?(Z|[+-]\d{2}(?::?\d{2}(?::\d{2})?)?)$/u;

/**
 * Days from 1970-01-01 to a civil date (Howard Hinnant's algorithm), valid for any year.
 * @param {number} year
 * @param {number} month 1 to 12
 * @param {number} day 1 to 31
 * @returns {number}
 */
function daysFromCivil(year, month, day) {
  const y = month <= 2 ? year - 1 : year;
  const era = Math.floor(y / 400);
  const yearOfEra = y - era * 400;
  const dayOfYear = Math.floor((153 * (month + (month > 2 ? -3 : 9)) + 2) / 5) + day - 1;
  const dayOfEra = yearOfEra * 365 + Math.floor(yearOfEra / 4) - Math.floor(yearOfEra / 100) + dayOfYear;
  return era * 146_097 + dayOfEra - 719_468;
}

/**
 * The civil date a day count from 1970-01-01 falls on.
 * @param {number} days
 * @returns {{ year: number, month: number, day: number }}
 */
function civilFromDays(days) {
  const z = days + 719_468;
  const era = Math.floor(z / 146_097);
  const dayOfEra = z - era * 146_097;
  const yearOfEra = Math.floor(
    (dayOfEra - Math.floor(dayOfEra / 1460) + Math.floor(dayOfEra / 36_524) - Math.floor(dayOfEra / 146_096)) / 365,
  );
  const dayOfYear = dayOfEra - (365 * yearOfEra + Math.floor(yearOfEra / 4) - Math.floor(yearOfEra / 100));
  const monthIndex = Math.floor((5 * dayOfYear + 2) / 153);
  const day = dayOfYear - Math.floor((153 * monthIndex + 2) / 5) + 1;
  const month = monthIndex < 10 ? monthIndex + 3 : monthIndex - 9;
  return { year: yearOfEra + era * 400 + (month <= 2 ? 1 : 0), month, day };
}

/**
 * @param {number} year
 * @param {number} month 1 to 12
 * @returns {number}
 */
function daysInMonth(year, month) {
  if (month === 2) return year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0) ? 29 : 28;
  return [4, 6, 9, 11].includes(month) ? 30 : 31;
}

/**
 * Parses an ISO 8601 timestamp that names its offset (`Z`, `+05:30`, `-0800`, `+05`) into epoch
 * milliseconds. A fraction finer than a millisecond is cut, not rounded. The date and the time must
 * exist: 29 February of a common year, a 60th second and a 24th hour are refused.
 * @param {string} text
 * @returns {number}
 * @throws {RangeError} when the text is not such a timestamp
 */
export function parseIsoInstant(text) {
  const match = ISO.exec(text);
  if (!match) throw new RangeError(`not an ISO 8601 timestamp with an offset: ${JSON.stringify(text)}`);
  const field = (/** @type {number} */ i) => Number(match[i] ?? "0");
  const [year, month, day, hour, minute, second] = [field(1), field(2), field(3), field(4), field(5), field(6)];
  const fraction = match[7] ?? "";
  const zone = match[8] ?? "Z";
  if (month < 1 || month > 12 || day < 1 || day > daysInMonth(year, month)) {
    throw new RangeError(`not a date: ${JSON.stringify(text)}`);
  }
  if (hour > 23 || minute > 59 || second > 59) throw new RangeError(`not a time of day: ${JSON.stringify(text)}`);
  const offsetMs = zone === "Z" ? 0 : offsetToMs(zone, text);
  const wholeSeconds = daysFromCivil(year, month, day) * 86_400 + hour * 3600 + minute * 60 + second;
  const millis = Number(`${fraction}000`.slice(0, 3));
  return wholeSeconds * 1000 + millis - offsetMs;
}
/**
 * @param {string} zone `+HH`, `+HHMM`, `+HH:MM` or `+HH:MM:SS`, with a sign
 * @param {string} text the whole timestamp, for the message
 * @returns {number} the offset in milliseconds
 */
function offsetToMs(zone, text) {
  const digits = zone.slice(1).replace(/:/gu, "");
  const hours = Number(digits.slice(0, 2));
  const minutes = Number(digits.slice(2, 4) || "0");
  const seconds = Number(digits.slice(4, 6) || "0");
  if (hours > 23 || minutes > 59 || seconds > 59) throw new RangeError(`not an offset: ${JSON.stringify(text)}`);
  const total = (hours * 3600 + minutes * 60 + seconds) * 1000;
  return zone.startsWith("-") ? -total : total;
}

/**
 * @param {number} value
 * @param {number} width
 * @returns {string}
 */
function pad(value, width) {
  return String(value).padStart(width, "0");
}

/**
 * The wall clock of an instant in a zone given as its offset from UTC.
 * @param {number} instant epoch milliseconds
 * @param {number} offsetMinutes minutes east of UTC, as the machine reports it on that date
 * @returns {{ year: number, month: number, day: number, hour: number, minute: number, second: number }}
 */
function wallClock(instant, offsetMinutes) {
  const local = Math.floor(instant / 1000) + offsetMinutes * 60;
  const days = Math.floor(local / 86_400);
  const rest = local - days * 86_400;
  return {
    ...civilFromDays(days),
    hour: Math.floor(rest / 3600),
    minute: Math.floor((rest % 3600) / 60),
    second: rest % 60,
  };
}

/**
 * Python's `datetime.now().astimezone().isoformat(timespec="seconds")`: `2026-12-21T04:05:06+02:00`.
 * @param {number} instant epoch milliseconds
 * @param {number} offsetMinutes minutes east of UTC
 * @returns {string}
 */
export function formatIso(instant, offsetMinutes) {
  const c = wallClock(instant, offsetMinutes);
  const sign = offsetMinutes < 0 ? "-" : "+";
  const absolute = Math.abs(offsetMinutes);
  const zone = `${sign}${pad(Math.floor(absolute / 60), 2)}:${pad(absolute % 60, 2)}`;
  return `${pad(c.year, 4)}-${pad(c.month, 2)}-${pad(c.day, 2)}T${pad(c.hour, 2)}:${pad(c.minute, 2)}:${pad(c.second, 2)}${zone}`;
}

/**
 * The local time as a file name carries it: `20261221T040506`.
 * @param {number} instant epoch milliseconds
 * @param {number} offsetMinutes minutes east of UTC
 * @returns {string}
 */
export function formatStamp(instant, offsetMinutes) {
  const c = wallClock(instant, offsetMinutes);
  return `${pad(c.year, 4)}${pad(c.month, 2)}${pad(c.day, 2)}T${pad(c.hour, 2)}${pad(c.minute, 2)}${pad(c.second, 2)}`;
}

/**
 * A number a file of the Python helper wrote in seconds, or this port writes in milliseconds. Epoch
 * seconds of any date after 1973 are below 1e11 and epoch milliseconds of any date after 1973 are
 * above it, so the size says which it is.
 * @param {number} value
 * @returns {number} milliseconds
 */
export function asMilliseconds(value) {
  return value < 1e11 ? Math.round(value * 1000) : value;
}
