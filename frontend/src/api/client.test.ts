import { beforeAll, describe, expect, it, vi } from "vitest";
import { ApiError, setUnauthorizedHandler } from "./client";
import { getMe, logIn, logOut, setBedtime, signUp } from "./endpoints";

// The real API is the default, so these switch the mock on and run against src/mocks/account.ts.
describe("mock account API", () => {
  beforeAll(() => {
    vi.stubEnv("VITE_USE_MOCK", "true");
  });

  it("rejects requests without a session with not_authenticated and calls the handler", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    await expect(getMe()).rejects.toMatchObject({ status: 401, code: "not_authenticated" });
    expect(handler).toHaveBeenCalledTimes(1);
    setUnauthorizedHandler(null);
  });

  it("signs up, then refuses the same username in any case", async () => {
    const user = await signUp({ username: "Thando", password: "correct horse" });
    expect(user).toEqual({ username: "Thando", bedtime: "23:00" });
    await expect(signUp({ username: "THANDO", password: "another pass" })).rejects.toMatchObject({
      status: 409,
      code: "username_taken",
    });
  });

  it("validates sign-up input", async () => {
    await expect(signUp({ username: "ab", password: "long enough" })).rejects.toBeInstanceOf(ApiError);
    await expect(signUp({ username: "valid_name", password: "short" })).rejects.toMatchObject({
      code: "validation_error",
    });
  });

  it("signs in without caring about case, and gives one error for a bad login", async () => {
    await logOut();
    await expect(logIn({ username: "thando", password: "wrong password" })).rejects.toMatchObject({
      status: 401,
      code: "invalid_credentials",
    });
    await expect(logIn({ username: "nobody", password: "whatever" })).rejects.toMatchObject({
      code: "invalid_credentials",
    });
    expect(await logIn({ username: "thando", password: "correct horse" })).toEqual({
      username: "Thando",
      bedtime: "23:00",
    });
  });

  it("saves any bedtime from 00:00 to 23:59 and rejects others", async () => {
    expect((await setBedtime("00:00")).bedtime).toBe("00:00");
    expect((await setBedtime("23:59")).bedtime).toBe("23:59");
    await expect(setBedtime("24:00")).rejects.toMatchObject({ code: "validation_error" });
    expect((await getMe()).bedtime).toBe("23:59");
  });

  it("signs out", async () => {
    await logOut();
    await expect(getMe()).rejects.toMatchObject({ code: "not_authenticated" });
  });
});
