// Africa/Johannesburg helpers. Nothing here reads the phone's own time zone.
// South Africa has no daylight saving, so the offset is always +02:00.

export const TIME_ZONE = "Africa/Johannesburg";
export const UTC_OFFSET = "+02:00";

const partsFormat = new Intl.DateTimeFormat("en-GB", {
  timeZone: TIME_ZONE,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

interface LocalParts {
  year: string;
  month: string;
  day: string;
  hour: string;
  minute: string;
}

function toDate(value: string | Date): Date {
  return typeof value === "string" ? new Date(value) : value;
}

function localParts(value: string | Date): LocalParts {
  const out: Record<string, string> = {};
  for (const part of partsFormat.formatToParts(toDate(value))) out[part.type] = part.value;
  return out as unknown as LocalParts;
}

/** The Africa/Johannesburg calendar day of a moment, as "YYYY-MM-DD". */
export function localDate(value: string | Date): string {
  const p = localParts(value);
  return `${p.year}-${p.month}-${p.day}`;
}

/** The Africa/Johannesburg clock time of a moment, as "HH:MM" (24-hour). */
export function formatTime(value: string | Date): string {
  const p = localParts(value);
  return `${p.hour}:${p.minute}`;
}

/** The date `days` after (or before, if negative) a "YYYY-MM-DD" date. */
export function addDays(date: string, days: number): string {
  const [y, m, d] = date.split("-").map(Number);
  const moved = new Date(Date.UTC(y, m - 1, d + days));
  return moved.toISOString().slice(0, 10);
}

/**
 * "HH:MM" when the moment is on today's Africa/Johannesburg day, otherwise with its day:
 * "Tomorrow 04:50", "Yesterday 23:50", or "12 Mar 04:50" for any other day.
 */
export function formatTimeWithDay(value: string | Date, now: Date = new Date()): string {
  const time = formatTime(value);
  const day = localDate(value);
  const today = localDate(now);
  if (day === today) return time;
  if (day === addDays(today, 1)) return `Tomorrow ${time}`;
  if (day === addDays(today, -1)) return `Yesterday ${time}`;
  const p = localParts(value);
  return `${Number(p.day)} ${MONTHS[Number(p.month) - 1]} ${time}`;
}

/** Turns a date ("YYYY-MM-DD") and "HH:MM" into a date-time with +02:00, for a request. */
export function toDateTime(date: string, time: string): string {
  return `${date}T${time}:00${UTC_OFFSET}`;
}
