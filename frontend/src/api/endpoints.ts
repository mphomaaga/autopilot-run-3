// One function per operationId in docs/api.yaml. Screens call only these.
import { request } from "./client";
import type {
  ClockTime,
  Drink,
  EntriesResponse,
  Entry,
  EntryUpdate,
  Estimate,
  Favourites,
  Friend,
  FriendRequest,
  FriendsPage,
  Health,
  LogInRequest,
  NewDrink,
  NewEntry,
  SignUpRequest,
  User,
  WeekSummary,
} from "./types";

export const getHealth = () => request<Health>("GET", "/api/health");

export const signUp = (body: SignUpRequest) => request<User>("POST", "/api/auth/signup", body);
export const logIn = (body: LogInRequest) => request<User>("POST", "/api/auth/login", body);
export const logOut = () => request<void>("POST", "/api/auth/logout");
export const getMe = () => request<User>("GET", "/api/me");
export const setBedtime = (bedtime: ClockTime) => request<User>("PUT", "/api/me/bedtime", { bedtime });

export const listDrinks = () => request<Drink[]>("GET", "/api/drinks");
export const createDrink = (body: NewDrink) => request<Drink>("POST", "/api/drinks", body);

export const listEntries = () => request<EntriesResponse>("GET", "/api/entries");
export const createEntry = (body: NewEntry) => request<Entry>("POST", "/api/entries", body);
export const updateEntry = (entryId: number, body: EntryUpdate) =>
  request<Entry>("PUT", `/api/entries/${entryId}`, body);
export const deleteEntry = (entryId: number) => request<void>("DELETE", `/api/entries/${entryId}`);
export const rateEntry = (entryId: number, stars: number) =>
  request<Entry>("PUT", `/api/entries/${entryId}/rating`, { stars });

export const getEstimate = () => request<Estimate>("GET", "/api/estimate");
export const getWeek = () => request<WeekSummary>("GET", "/api/summary/week");

export const getFavourites = () => request<Favourites>("GET", "/api/favourites");

export const listFriends = () => request<FriendsPage>("GET", "/api/friends");
export const sendFriendRequest = (username: string) =>
  request<FriendRequest>("POST", "/api/friends", { username });
export const acceptFriendRequest = (friendshipId: number) =>
  request<Friend>("POST", `/api/friends/${friendshipId}/accept`);
export const deleteFriendship = (friendshipId: number) =>
  request<void>("DELETE", `/api/friends/${friendshipId}`);
