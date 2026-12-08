import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { addDays, formatTime, formatTimeWithDay, localDate, toDateTime } from "./time";

// Run every test with the "phone" in a time zone far from South Africa.
const originalTZ = process.env.TZ;

beforeAll(() => {
  process.env.TZ = "America/Los_Angeles";
});

afterAll(() => {
  if (originalTZ === undefined) delete process.env.TZ;
  else process.env.TZ = originalTZ;
});

describe("time helpers ignore the phone's time zone", () => {
  it("really runs in another time zone", () => {
    // Los Angeles is 8 hours behind UTC in March, before daylight saving starts.
    expect(new Date("2026-03-10T12:00:00Z").getTimezoneOffset()).not.toBe(0);
  });

  it("shows a time in Africa/Johannesburg", () => {
    expect(formatTime("2026-03-10T06:00:00Z")).toBe("08:00");
  });

  it("handles a time just after local midnight", () => {
    // 22:05 UTC on 9 March is 00:05 on 10 March in Johannesburg.
    const moment = "2026-03-09T22:05:00Z";
    expect(formatTime(moment)).toBe("00:05");
    expect(localDate(moment)).toBe("2026-03-10");
  });

  it("handles a time just before local midnight", () => {
    const moment = "2026-03-10T21:59:00Z";
    expect(formatTime(moment)).toBe("23:59");
    expect(localDate(moment)).toBe("2026-03-10");
  });

  it("leaves out the day for a time today", () => {
    const now = new Date("2026-03-10T10:00:00Z"); // 12:00 on 10 March
    expect(formatTimeWithDay("2026-03-10T16:00:00Z", now)).toBe("18:00");
  });

  it("names the day for a time that falls tomorrow", () => {
    const now = new Date("2026-03-10T10:00:00Z"); // 12:00 on 10 March
    // 22:30 UTC is 00:30 on 11 March in Johannesburg, though it is still "today" in Los Angeles.
    expect(formatTimeWithDay("2026-03-10T22:30:00Z", now)).toBe("Tomorrow 00:30");
  });

  it("names the day for a time from yesterday", () => {
    const now = new Date("2026-03-09T22:05:00Z"); // 00:05 on 10 March
    expect(formatTimeWithDay("2026-03-09T21:50:00Z", now)).toBe("Yesterday 23:50");
  });

  it("gives the date for any other day", () => {
    const now = new Date("2026-03-10T10:00:00Z");
    expect(formatTimeWithDay("2026-03-15T02:00:00Z", now)).toBe("15 Mar 04:00");
  });

  it("builds a date-time with +02:00", () => {
    expect(toDateTime("2026-03-10", "08:00")).toBe("2026-03-10T08:00:00+02:00");
    expect(new Date(toDateTime("2026-03-10", "00:00")).toISOString()).toBe("2026-03-09T22:00:00.000Z");
  });

  it("adds days across month ends", () => {
    expect(addDays("2026-02-28", 1)).toBe("2026-03-01");
    expect(addDays("2026-03-01", -1)).toBe("2026-02-28");
  });
});
