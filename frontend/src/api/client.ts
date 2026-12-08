import type { ErrorBody, ErrorCode } from "./types";

/** `network_error` is made here when the server can't be reached; the API never returns it. */
export type ApiErrorCode = ErrorCode | "network_error";

export class ApiError extends Error {
  readonly status: number;
  readonly code: ApiErrorCode;

  constructor(status: number, code: ApiErrorCode, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export type Method = "GET" | "POST" | "PUT" | "DELETE";

// The real API is used unless VITE_USE_MOCK=true. Written as a direct comparison so the
// bundler folds it to a constant in a normal build and drops the mock code from dist/.
function useMock(): boolean {
  return import.meta.env.VITE_USE_MOCK === "true";
}

let unauthorizedHandler: (() => void) | null = null;

/** Called on every 401 `not_authenticated`, from the mock and the real API alike. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

/** A sentence a screen can show for any error. */
export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  return "Something went wrong. Please try again.";
}

async function send<T>(method: Method, path: string, body?: unknown): Promise<T> {
  if (useMock()) {
    const { handleMock } = await import("../mocks");
    return (await handleMock(method, path, body)) as T;
  }
  return sendReal<T>(method, path, body);
}

async function sendReal<T>(method: Method, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      method,
      credentials: "same-origin",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network_error", "Can't reach the server. Check your connection and try again.");
  }
  if (res.status === 204) return undefined as T;
  let data: unknown;
  try {
    data = await res.json();
  } catch {
    data = undefined;
  }
  if (!res.ok) {
    const err = (data as Partial<ErrorBody> | undefined)?.error;
    if (err && typeof err.code === "string" && typeof err.message === "string") {
      throw new ApiError(res.status, err.code, err.message);
    }
    throw new ApiError(res.status, "internal_error", "Something went wrong on the server. Please try again.");
  }
  return data as T;
}

/** Sends a request and returns the parsed body (undefined for 204). Throws ApiError. */
export async function request<T>(method: Method, path: string, body?: unknown): Promise<T> {
  try {
    return await send<T>(method, path, body);
  } catch (err) {
    if (err instanceof ApiError && err.code === "not_authenticated") unauthorizedHandler?.();
    throw err;
  }
}
