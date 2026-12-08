import { ApiError } from "../api/client";
import type { Favourites, Friend, FriendRequest, FriendsPage, TopFive } from "../api/types";
import { requireUser, users } from "./session";
import type { Route } from "./types";

// Mock favourites and friends, following docs/api.yaml. In-memory only.
// A username containing "empty" has no favourites and no most-logged drink (for trying the empty state).

const MY_TOP: TopFive = [
  { drink_name: "Cappuccino", average_stars: 4.666666666666667 },
  { drink_name: "Flat white", average_stars: 4.5 },
  { drink_name: "Red Bull", average_stars: 4 },
  { drink_name: "Rooibos latte", average_stars: 3.75 },
  { drink_name: "Instant coffee", average_stars: 3.2 },
];

/** People who exist in the mock besides the ones who sign up, with the top 5 their friends can see. */
const SEED: Record<string, { username: string; top: TopFive }> = {
  lerato: {
    username: "Lerato",
    top: [
      { drink_name: "Espresso", average_stars: 4.8 },
      { drink_name: "Green tea", average_stars: 4.25 },
      { drink_name: "Coke", average_stars: 3 },
    ],
  },
  sipho: { username: "Sipho", top: [] },
  naledi: {
    username: "Naledi",
    top: [
      { drink_name: "Flat white", average_stars: 5 },
      { drink_name: "Monster", average_stars: 4.333333333333333 },
      { drink_name: "Iced coffee", average_stars: 4 },
      { drink_name: "Cappuccino", average_stars: 3.5 },
      { drink_name: "Black tea", average_stars: 3.4 },
    ],
  },
  thabo: { username: "Thabo", top: [{ drink_name: "Americano", average_stars: 4.1 }] },
};

interface Friendship {
  id: number;
  /** Lower-case username of who sent the request. */
  from: string;
  /** Lower-case username of who received it. */
  to: string;
  accepted: boolean;
}

let nextId = 1;
const friendships: Friendship[] = [];
const seeded = new Set<string>();

function displayName(key: string): string {
  return users.get(key)?.username ?? SEED[key]?.username ?? key;
}

function topOf(key: string): TopFive {
  return SEED[key]?.top ?? [];
}

function exists(key: string): boolean {
  return users.has(key) || key in SEED;
}

const byName = (a: { username: string }, b: { username: string }) =>
  a.username.toLowerCase().localeCompare(b.username.toLowerCase());

/** The first time someone opens Friends, give them one friend and one request each way. */
function ensureSeeded(me: string): void {
  if (seeded.has(me)) return;
  seeded.add(me);
  if (me in SEED) return;
  friendships.push(
    { id: nextId++, from: "lerato", to: me, accepted: true },
    { id: nextId++, from: "sipho", to: me, accepted: false },
    { id: nextId++, from: me, to: "naledi", accepted: false },
  );
}

function other(f: Friendship, me: string): string {
  return f.from === me ? f.to : f.from;
}

function mine(me: string): Friendship[] {
  return friendships.filter((f) => f.from === me || f.to === me);
}

function page(me: string): FriendsPage {
  const list = mine(me);
  const friends: Friend[] = list
    .filter((f) => f.accepted)
    .map((f) => ({ id: f.id, username: displayName(other(f, me)), top: topOf(other(f, me)) }));
  const incoming: FriendRequest[] = list
    .filter((f) => !f.accepted && f.to === me)
    .map((f) => ({ id: f.id, username: displayName(f.from) }));
  const outgoing: FriendRequest[] = list
    .filter((f) => !f.accepted && f.from === me)
    .map((f) => ({ id: f.id, username: displayName(f.to) }));
  return { friends: friends.sort(byName), incoming: incoming.sort(byName), outgoing: outgoing.sort(byName) };
}

function myKey(): string {
  return requireUser().username.toLowerCase();
}

function find(id: string, me: string): Friendship {
  const f = friendships.find((x) => x.id === Number(id) && (x.from === me || x.to === me));
  if (!f) throw new ApiError(404, "friendship_not_found", "There's no such friend or request.");
  return f;
}

export const socialRoutes: Route[] = [
  {
    method: "GET",
    pattern: /^\/api\/favourites$/,
    handler: (): Favourites => {
      const user = requireUser();
      if (user.username.toLowerCase().includes("empty")) return { top: [], most_logged: null };
      return { top: MY_TOP, most_logged: { drink_name: "Instant coffee", count: 12 } };
    },
  },
  {
    method: "GET",
    pattern: /^\/api\/friends$/,
    handler: () => {
      const me = myKey();
      ensureSeeded(me);
      return page(me);
    },
  },
  {
    method: "POST",
    pattern: /^\/api\/friends$/,
    handler: ({ body }) => {
      const me = myKey();
      ensureSeeded(me);
      const username = typeof body === "object" && body !== null ? (body as { username?: unknown }).username : undefined;
      if (typeof username !== "string" || username.length < 1 || username.length > 128) {
        throw new ApiError(422, "validation_error", "username must be 1 to 128 characters.");
      }
      const key = username.toLowerCase();
      if (!exists(key)) throw new ApiError(404, "user_not_found", "Nobody has that username.");
      if (key === me) throw new ApiError(409, "cannot_friend_self", "You can't send a friend request to yourself.");
      if (friendships.some((f) => (f.from === me && f.to === key) || (f.from === key && f.to === me))) {
        throw new ApiError(409, "friendship_exists", "You're already friends, or a request is already open.");
      }
      const f: Friendship = { id: nextId++, from: me, to: key, accepted: false };
      friendships.push(f);
      return { id: f.id, username: displayName(key) } satisfies FriendRequest;
    },
  },
  {
    method: "POST",
    pattern: /^\/api\/friends\/(\d+)\/accept$/,
    handler: ({ params }) => {
      const me = myKey();
      const f = find(params[0], me);
      if (f.from === me) throw new ApiError(403, "not_receiver", "Only the person who received the request can accept it.");
      f.accepted = true;
      return { id: f.id, username: displayName(f.from), top: topOf(f.from) } satisfies Friend;
    },
  },
  {
    method: "DELETE",
    pattern: /^\/api\/friends\/(\d+)$/,
    handler: ({ params }) => {
      const me = myKey();
      const f = find(params[0], me);
      friendships.splice(friendships.indexOf(f), 1);
      return undefined;
    },
  },
];
