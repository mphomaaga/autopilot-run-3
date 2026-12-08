import type { CurvePoint, Estimate, WeekSummary } from "../api/types";
import { addDays, localDate, toDateTime } from "../lib/time";
import { requireUser } from "./session";
import type { Route } from "./types";

// Mock estimate and week summary, worked out the way docs/architecture.md ("Caffeine maths") says.
// The drinks are made up around the current time. A username containing "empty" has no drinks;
// one containing "heavy" has passed the 400 mg limit. Neither is in the contract: they are for trying the screen.

const HOUR = 3_600_000;
const MINUTE = 60_000;
const HALF_LIFE_H = 5;

interface MockDrink {
  at: number;
  mg: number;
}

const at = (date: string, time: string) => new Date(toDateTime(date, time)).getTime();
const iso = (ms: number) => new Date(ms).toISOString().replace(".000Z", "Z");

function drinksFor(username: string, now: number, dayStart: number): MockDrink[] {
  const name = username.toLowerCase();
  if (name.includes("empty")) return [];
  if (name.includes("heavy")) {
    return [0, 1, 2, 3, 4].map((i) => ({ at: Math.max(dayStart, now - (i + 1) * 10 * MINUTE), mg: 90 }));
  }
  const date = localDate(new Date(now));
  return [
    { at: dayStart - 10 * MINUTE, mg: 100 }, // just before midnight: carries over, not in today's total
    { at: at(date, "07:30"), mg: 95 },
    { at: at(date, "12:00"), mg: 80 },
    { at: at(date, "15:30"), mg: 160 },
  ].filter((d) => d.at <= now);
}

function amountAt(drinks: MockDrink[], t: number): number {
  return drinks
    .filter((d) => d.at <= t)
    .reduce((sum, d) => sum + d.mg * 0.5 ** ((t - d.at) / HOUR / HALF_LIFE_H), 0);
}

function buildEstimate(username: string, bedtimeTime: string): Estimate {
  const now = Math.floor(Date.now() / 1000) * 1000;
  const today = localDate(new Date(now));
  const tomorrow = addDays(today, 1);
  const dayStart = at(today, "00:00");
  const dayEnd = at(tomorrow, "00:00");
  const drinks = drinksFor(username, now, dayStart);

  const current = amountAt(drinks, now);
  const isSafeNow = current < 50;
  let safeAt: string | null = null;
  if (!isSafeNow) {
    const seconds = Math.round(now / 1000 + 5 * Math.log2(current / 50) * 3600);
    safeAt = iso(Math.ceil((seconds * 1000) / MINUTE) * MINUTE);
  }

  const todayTotal = drinks.filter((d) => d.at >= dayStart).reduce((sum, d) => sum + d.mg, 0);

  // 12:00 to 23:59 is today. 00:00 to 11:59 is today if it is later than now, otherwise tomorrow.
  const bedToday = at(today, bedtimeTime);
  const bedAt = Number(bedtimeTime.slice(0, 2)) >= 12 || bedToday > now ? bedToday : at(tomorrow, bedtimeTime);
  const end = Math.max(dayEnd, bedAt);

  // One point every 15 minutes, one at the end, and two at each drink: just before it, then with it.
  const byTime = new Map<number, CurvePoint[]>();
  const drinkTimes = [...new Set(drinks.filter((d) => d.at >= dayStart).map((d) => d.at))];
  for (const t of drinkTimes) {
    const before = drinks.filter((d) => d.at < t);
    byTime.set(t, [
      { at: iso(t), mg: amountAt(before, t) },
      { at: iso(t), mg: amountAt(drinks, t) },
    ]);
  }
  for (let t = dayStart; t <= end; t += 15 * MINUTE) {
    if (!byTime.has(t)) byTime.set(t, [{ at: iso(t), mg: amountAt(drinks, t) }]);
  }
  if (!byTime.has(end)) byTime.set(end, [{ at: iso(end), mg: amountAt(drinks, end) }]);
  const points = [...byTime.entries()].sort((a, b) => a[0] - b[0]).flatMap(([, p]) => p);

  return {
    as_of: iso(now),
    current_mg: current,
    safe_to_sleep: { is_safe_now: isSafeNow, at: safeAt },
    today: { date: today, total_mg: todayTotal, limit_mg: 400, limit_reached: todayTotal >= 400 - 1e-6 },
    bedtime: { time: bedtimeTime, at: iso(bedAt), estimated_mg: amountAt(drinks, bedAt) },
    curve: { start: iso(dayStart), end: iso(end), points },
  };
}

function buildWeek(username: string, bedtimeTime: string): WeekSummary {
  const today = localDate(new Date());
  const earlier = username.toLowerCase().includes("empty") ? [0, 0, 0, 0, 0, 0] : [180, 240, 0, 320, 95, 410];
  const todayTotal = buildEstimate(username, bedtimeTime).today.total_mg;
  const totals = [...earlier, todayTotal];
  return { days: totals.map((total_mg, i) => ({ date: addDays(today, i - 6), total_mg })) };
}

export const homeRoutes: Route[] = [
  {
    method: "GET",
    pattern: /^\/api\/estimate$/,
    handler: () => {
      const user = requireUser();
      return buildEstimate(user.username, user.bedtime);
    },
  },
  {
    method: "GET",
    pattern: /^\/api\/summary\/week$/,
    handler: () => {
      const user = requireUser();
      return buildWeek(user.username, user.bedtime);
    },
  },
];
