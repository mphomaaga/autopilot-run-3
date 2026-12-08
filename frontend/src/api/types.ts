// One type per schema in docs/api.yaml. Date-times are ISO strings ending in Z; dates are YYYY-MM-DD.

export type ErrorCode =
  | "validation_error"
  | "not_authenticated"
  | "invalid_credentials"
  | "username_taken"
  | "drink_not_found"
  | "entry_not_found"
  | "entry_locked"
  | "time_in_future"
  | "not_today"
  | "day_changed"
  | "user_not_found"
  | "cannot_friend_self"
  | "friendship_exists"
  | "friendship_not_found"
  | "not_receiver"
  | "not_found"
  | "method_not_allowed"
  | "internal_error";

export interface ErrorBody {
  error: { code: ErrorCode; message: string };
}

/** A 24-hour clock time "HH:MM" in Africa/Johannesburg. */
export type ClockTime = string;

export interface SignUpRequest {
  username: string;
  password: string;
}

export interface LogInRequest {
  username: string;
  password: string;
}

export interface User {
  username: string;
  bedtime: ClockTime;
}

export type SizeMl = number;

export interface Drink {
  id: number;
  name: string;
  is_custom: boolean;
  caffeine_mg_per_100ml: number;
  preset_sizes_ml: SizeMl[];
}

export interface NewDrink {
  name: string;
  serving_ml: SizeMl;
  caffeine_mg: number;
}

export interface NewEntry {
  drink_id: number;
  size_ml: SizeMl;
  consumed_at?: string | null;
}

export interface EntryUpdate {
  drink_id: number;
  size_ml: SizeMl;
  consumed_at: string;
}

export interface Entry {
  id: number;
  drink_id: number;
  drink_name: string;
  size_ml: SizeMl;
  consumed_at: string;
  caffeine_mg: number;
  stars: number | null;
}

export interface LogDay {
  date: string;
  total_mg: number;
  entries: Entry[];
}

export interface EntriesResponse {
  today: LogDay;
  yesterday: LogDay;
}

export interface CurvePoint {
  at: string;
  mg: number;
}

export interface Estimate {
  as_of: string;
  current_mg: number;
  safe_to_sleep: { is_safe_now: boolean; at: string | null };
  today: { date: string; total_mg: number; limit_mg: 400; limit_reached: boolean };
  bedtime: { time: ClockTime; at: string; estimated_mg: number };
  curve: { start: string; end: string; points: CurvePoint[] };
}

export interface WeekDay {
  date: string;
  total_mg: number;
}

export interface WeekSummary {
  days: WeekDay[];
}

export interface TopDrink {
  drink_name: string;
  average_stars: number;
}

export type TopFive = TopDrink[];

export interface Favourites {
  top: TopFive;
  most_logged: { drink_name: string; count: number } | null;
}

export interface Friend {
  id: number;
  username: string;
  top: TopFive;
}

export interface FriendRequest {
  id: number;
  username: string;
}

export interface FriendsPage {
  friends: Friend[];
  incoming: FriendRequest[];
  outgoing: FriendRequest[];
}

export interface Health {
  status: "ok";
}
