import { ApiError } from "../api/client";
import type { User } from "../api/types";

export interface MockUser extends User {
  password: string;
}

/** In-memory accounts, keyed by lower-case username. */
export const users = new Map<string, MockUser>();

let currentKey: string | null = null;

export function signInAs(key: string | null): void {
  currentKey = key;
}

/** The signed-in mock user, or throws 401 `not_authenticated`. Other mock areas call this first. */
export function requireUser(): MockUser {
  const user = currentKey ? users.get(currentKey) : undefined;
  if (!user) throw new ApiError(401, "not_authenticated", "Please sign in to continue.");
  return user;
}

export function publicUser(user: MockUser): User {
  return { username: user.username, bedtime: user.bedtime };
}
