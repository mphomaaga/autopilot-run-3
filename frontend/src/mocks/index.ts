import { ApiError, type Method } from "../api/client";
import { accountRoutes } from "./account";
import { homeRoutes } from "./home";
import { logRoutes } from "./log";
import { socialRoutes } from "./social";
import type { Route } from "./types";

const systemRoutes: Route[] = [
  { method: "GET", pattern: /^\/api\/health$/, handler: () => ({ status: "ok" }) },
];

const routes: Route[] = [...systemRoutes, ...accountRoutes, ...logRoutes, ...homeRoutes, ...socialRoutes];

/** Answers a request the way docs/api.yaml says the real API would. */
export async function handleMock(method: Method, path: string, body?: unknown): Promise<unknown> {
  const url = path.split("?")[0];
  let pathMatched = false;
  for (const route of routes) {
    const match = route.pattern.exec(url);
    if (!match) continue;
    pathMatched = true;
    if (route.method !== method) continue;
    // Copy the body in and the result out, so callers can't change the mock's data.
    const result = route.handler({
      params: match.slice(1),
      body: body === undefined ? undefined : JSON.parse(JSON.stringify(body)),
    });
    return result === undefined ? undefined : JSON.parse(JSON.stringify(result));
  }
  if (pathMatched) throw new ApiError(405, "method_not_allowed", "That method isn't allowed here.");
  throw new ApiError(404, "not_found", "Nothing here.");
}
