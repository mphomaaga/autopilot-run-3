import { ApiError } from "../api/client";
import type { Drink, Entry, LogDay } from "../api/types";
import { addDays, localDate } from "../lib/time";
import { requireUser } from "./session";
import type { Route } from "./types";

// Mock of the `drinks` and `entries` tags in docs/api.yaml. Data is kept in memory, per user.

const CATALOGUE: Array<[string, number, number[]]> = [
  ["Red Bull", 32, [250, 355, 473]],
  ["Monster Energy", 32, [500]],
  ["Monster Ultra", 30, [500]],
  ["Score Energy", 32, [500]],
  ["Dragon Energy", 32, [500]],
  ["Play Energy", 32, [500]],
  ["Switch Energy", 32, [500]],
  ["Coke", 9.6, [300, 440, 500]],
  ["Coke Zero", 9.6, [300, 440, 500]],
  ["Pepsi", 10.7, [330, 440, 500]],
  ["Filter coffee", 40, [250, 350]],
  ["Instant coffee", 26, [250, 350]],
  ["Espresso", 212, [30, 60]],
  ["Americano", 25, [250, 350]],
  ["Cappuccino", 25, [250, 350]],
  ["Latte", 18, [350, 250]],
  ["Flat white", 64, [200]],
  ["Cold brew coffee", 43, [350, 250]],
  ["Black tea", 20, [250, 350]],
  ["Green tea", 12, [250, 350]],
];

const catalogue: Drink[] = CATALOGUE.map(([name, per100, sizes], i) => ({
  id: i + 1,
  name,
  is_custom: false,
  caffeine_mg_per_100ml: per100,
  preset_sizes_ml: sizes,
}));

interface UserData {
  drinks: Drink[];
  entries: Entry[];
}

const data = new Map<string, UserData>();
let nextDrinkId = catalogue.length + 1;
let nextEntryId = 1;

/** The signed-in user's data. Throws 401 `not_authenticated` first, as the real API does. */
function mine(): UserData {
  const key = requireUser().username.toLowerCase();
  let d = data.get(key);
  if (!d) {
    d = { drinks: [], entries: [] };
    data.set(key, d);
  }
  return d;
}

function invalid(message: string): ApiError {
  return new ApiError(422, "validation_error", message);
}

function fields(body: unknown): Record<string, unknown> {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    throw invalid("The request body must be a JSON object.");
  }
  return body as Record<string, unknown>;
}

function intField(value: unknown, field: string, min: number, max: number): number {
  if (typeof value !== "number" || !Number.isInteger(value) || value < min || value > max) {
    throw invalid(`${field} must be a whole number from ${min} to ${max}.`);
  }
  return value;
}

function idField(value: unknown, field: string): number {
  if (typeof value !== "number" || !Number.isInteger(value)) {
    throw invalid(`${field} must be a whole number.`);
  }
  return value;
}

const WITH_OFFSET = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2})$/i;

function instantField(value: unknown, field: string): Date {
  if (typeof value !== "string" || !WITH_OFFSET.test(value) || Number.isNaN(Date.parse(value))) {
    throw invalid(`${field} must be a date and time with an offset, like 2026-03-10T08:00:00+02:00.`);
  }
  return new Date(value);
}

function iso(date: Date): string {
  return new Date(Math.floor(date.getTime() / 1000) * 1000).toISOString().replace(".000Z", "Z");
}

function now(): Date {
  return new Date(Math.floor(Date.now() / 1000) * 1000);
}

function allDrinks(d: UserData): Drink[] {
  return [...catalogue, ...d.drinks];
}

function findDrink(d: UserData, id: number): Drink {
  const drink = allDrinks(d).find((x) => x.id === id);
  if (!drink) throw new ApiError(404, "drink_not_found", "That drink doesn't exist.");
  return drink;
}

function caffeineFor(drink: Drink, sizeMl: number): number {
  return (drink.caffeine_mg_per_100ml * sizeMl) / 100;
}

function entryIdParam(param: string): number {
  if (!/^\d+$/.test(param)) throw invalid("entry_id must be a whole number.");
  return Number(param);
}

/** Finds the user's entry and checks it can still be changed: 404 `entry_not_found`, then 409 `entry_locked`. */
function editableEntry(d: UserData, id: number): Entry {
  const entry = d.entries.find((e) => e.id === id);
  if (!entry) throw new ApiError(404, "entry_not_found", "That drink isn't in your log.");
  const yesterday = addDays(localDate(now()), -1);
  if (localDate(entry.consumed_at) < yesterday) {
    throw new ApiError(409, "entry_locked", "You can only change drinks from today and yesterday.");
  }
  return entry;
}

function logDay(d: UserData, date: string): LogDay {
  const entries = d.entries
    .filter((e) => localDate(e.consumed_at) === date)
    .sort((a, b) => (a.consumed_at === b.consumed_at ? b.id - a.id : a.consumed_at < b.consumed_at ? 1 : -1));
  return { date, total_mg: entries.reduce((sum, e) => sum + e.caffeine_mg, 0), entries };
}

export const logRoutes: Route[] = [
  {
    method: "GET",
    pattern: /^\/api\/drinks$/,
    handler: () => {
      const d = mine();
      return allDrinks(d).sort((a, b) => {
        const byName = a.name.toLowerCase().localeCompare(b.name.toLowerCase());
        return byName !== 0 ? byName : a.id - b.id;
      });
    },
  },
  {
    method: "POST",
    pattern: /^\/api\/drinks$/,
    handler: ({ body }) => {
      const d = mine();
      const b = fields(body);
      if (typeof b.name !== "string" || b.name.trim().length < 1 || b.name.trim().length > 60) {
        throw invalid("name must be 1 to 60 characters.");
      }
      const servingMl = intField(b.serving_ml, "serving_ml", 1, 2000);
      const caffeineMg = intField(b.caffeine_mg, "caffeine_mg", 1, 1000);
      const drink: Drink = {
        id: nextDrinkId++,
        name: b.name.trim(),
        is_custom: true,
        caffeine_mg_per_100ml: (caffeineMg * 100) / servingMl,
        preset_sizes_ml: [servingMl],
      };
      d.drinks.push(drink);
      return drink;
    },
  },
  {
    method: "GET",
    pattern: /^\/api\/entries$/,
    handler: () => {
      const d = mine();
      const today = localDate(now());
      return { today: logDay(d, today), yesterday: logDay(d, addDays(today, -1)) };
    },
  },
  {
    method: "POST",
    pattern: /^\/api\/entries$/,
    handler: ({ body }) => {
      const d = mine();
      const b = fields(body);
      const drinkId = idField(b.drink_id, "drink_id");
      const sizeMl = intField(b.size_ml, "size_ml", 1, 2000);
      const given =
        b.consumed_at === undefined || b.consumed_at === null ? null : instantField(b.consumed_at, "consumed_at");
      const drink = findDrink(d, drinkId);
      const current = now();
      const at = given ?? current;
      if (at.getTime() > current.getTime()) {
        throw new ApiError(422, "time_in_future", "The time can't be in the future.");
      }
      if (localDate(at) < localDate(current)) {
        throw new ApiError(422, "not_today", "You can only log a drink for today.");
      }
      const entry: Entry = {
        id: nextEntryId++,
        drink_id: drink.id,
        drink_name: drink.name,
        size_ml: sizeMl,
        consumed_at: iso(at),
        caffeine_mg: caffeineFor(drink, sizeMl),
        stars: null,
      };
      d.entries.push(entry);
      return entry;
    },
  },
  {
    method: "PUT",
    pattern: /^\/api\/entries\/([^/]+)$/,
    handler: ({ params, body }) => {
      const d = mine();
      const id = entryIdParam(params[0]);
      const b = fields(body);
      const drinkId = idField(b.drink_id, "drink_id");
      const sizeMl = intField(b.size_ml, "size_ml", 1, 2000);
      const at = instantField(b.consumed_at, "consumed_at");
      const entry = editableEntry(d, id);
      const drink = findDrink(d, drinkId);
      if (at.getTime() > now().getTime()) {
        throw new ApiError(422, "time_in_future", "The time can't be in the future.");
      }
      if (localDate(at) !== localDate(entry.consumed_at)) {
        throw new ApiError(422, "day_changed", "A drink has to stay on the day it was logged.");
      }
      entry.drink_id = drink.id;
      entry.drink_name = drink.name;
      entry.size_ml = sizeMl;
      entry.consumed_at = iso(at);
      entry.caffeine_mg = caffeineFor(drink, sizeMl);
      return entry;
    },
  },
  {
    method: "DELETE",
    pattern: /^\/api\/entries\/([^/]+)$/,
    handler: ({ params }) => {
      const d = mine();
      const id = entryIdParam(params[0]);
      const entry = editableEntry(d, id);
      d.entries.splice(d.entries.indexOf(entry), 1);
      return undefined;
    },
  },
  {
    method: "PUT",
    pattern: /^\/api\/entries\/([^/]+)\/rating$/,
    handler: ({ params, body }) => {
      const d = mine();
      const id = entryIdParam(params[0]);
      const stars = intField(fields(body).stars, "stars", 1, 5);
      const entry = editableEntry(d, id);
      entry.stars = stars;
      return entry;
    },
  },
];
