import { ApiError } from "../api/client";
import type { Route } from "./types";
import { publicUser, requireUser, signInAs, users } from "./session";
import type { MockUser } from "./session";

const USERNAME = /^[A-Za-z0-9_]{3,30}$/;
const CLOCK_TIME = /^([01][0-9]|2[0-3]):[0-5][0-9]$/;

function invalid(message: string): ApiError {
  return new ApiError(422, "validation_error", message);
}

function fields(body: unknown): Record<string, unknown> {
  if (typeof body !== "object" || body === null) throw invalid("The request body must be a JSON object.");
  return body as Record<string, unknown>;
}

function text(value: unknown, field: string, min: number, max: number): string {
  if (typeof value !== "string" || value.length < min || value.length > max) {
    throw invalid(`${field} must be ${min} to ${max} characters.`);
  }
  return value;
}

export const accountRoutes: Route[] = [
  {
    method: "POST",
    pattern: /^\/api\/auth\/signup$/,
    handler: ({ body }) => {
      const b = fields(body);
      const username = b.username;
      if (typeof username !== "string" || !USERNAME.test(username)) {
        throw invalid("username must be 3 to 30 letters, digits or underscores.");
      }
      const password = text(b.password, "password", 8, 128);
      const key = username.toLowerCase();
      if (users.has(key)) throw new ApiError(409, "username_taken", "That username is already taken.");
      const user: MockUser = { username, password, bedtime: "23:00" };
      users.set(key, user);
      signInAs(key);
      return publicUser(user);
    },
  },
  {
    method: "POST",
    pattern: /^\/api\/auth\/login$/,
    handler: ({ body }) => {
      const b = fields(body);
      const username = text(b.username, "username", 1, 128);
      const password = text(b.password, "password", 1, 128);
      const key = username.toLowerCase();
      const user = users.get(key);
      if (!user || user.password !== password) {
        throw new ApiError(401, "invalid_credentials", "Wrong username or password.");
      }
      signInAs(key);
      return publicUser(user);
    },
  },
  {
    method: "POST",
    pattern: /^\/api\/auth\/logout$/,
    handler: () => {
      signInAs(null);
      return undefined;
    },
  },
  {
    method: "GET",
    pattern: /^\/api\/me$/,
    handler: () => publicUser(requireUser()),
  },
  {
    method: "PUT",
    pattern: /^\/api\/me\/bedtime$/,
    handler: ({ body }) => {
      const user = requireUser();
      const bedtime = fields(body).bedtime;
      if (typeof bedtime !== "string" || !CLOCK_TIME.test(bedtime)) {
        throw invalid("bedtime must be a time from 00:00 to 23:59.");
      }
      user.bedtime = bedtime;
      return publicUser(user);
    },
  },
];
