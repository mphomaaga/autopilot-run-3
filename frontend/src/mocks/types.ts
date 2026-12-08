import type { Method } from "../api/client";

export interface MockContext {
  /** Capture groups of the path pattern, as strings. */
  params: string[];
  body: unknown;
}

/** A handler returns the response body (undefined for 204) or throws ApiError. */
export interface Route {
  method: Method;
  pattern: RegExp;
  handler: (ctx: MockContext) => unknown;
}
