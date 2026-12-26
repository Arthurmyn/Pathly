import { describe, expect, it } from "vitest";
import { ApiError, NETWORK_ERROR, type Client } from "@/lib/api/client";
import { authMessage } from "@/lib/auth/messages";
import { EXPIRY_MARGIN_MS, homeOf, parseSession, roleFromApi, safeNext, SESSION_KEY, sessionFromToken, type Session } from "@/lib/auth/session";
import { createAuthStore } from "@/lib/auth/store";

const NOW = Date.UTC(2026, 11, 26, 10, 0, 0);
const API_USER = { id: 7, email: "a@example.com", role: "applicant", created_at: "2026-12-26T10:00:00Z" };
const TOKEN = { access_token: "tok", token_type: "bearer", expires_in: 1800, user: API_USER };
const SESSION: Session = { token: "tok", expiresAt: NOW + 1800_000 - EXPIRY_MARGIN_MS, user: { id: 7, email: "a@example.com", role: "applicant" } };

describe("session", () => {
  it("maps the API's roles and refuses unknown ones", () => {
    expect(roleFromApi("applicant")).toBe("applicant");
    expect(roleFromApi("administrator")).toBe("admin");
    expect(roleFromApi("mentor")).toBeNull();
    expect(sessionFromToken({ ...TOKEN, user: { ...API_USER, role: "mentor" } }, NOW)).toBeNull();
  });

  it("ends a little before the token does", () => {
    expect(sessionFromToken(TOKEN, NOW)).toEqual(SESSION);
  });

  it("reads back only a well-formed session that has not expired", () => {
    const raw = JSON.stringify(SESSION);
    expect(parseSession(raw, NOW)).toEqual(SESSION);
    expect(parseSession(raw, SESSION.expiresAt)).toBeNull();
    expect(parseSession(null, NOW)).toBeNull();
    expect(parseSession("{not json", NOW)).toBeNull();
    expect(parseSession(JSON.stringify({ ...SESSION, token: "" }), NOW)).toBeNull();
    expect(parseSession(JSON.stringify({ ...SESSION, user: { ...SESSION.user, role: "administrator" } }), NOW)).toBeNull();
    expect(parseSession(JSON.stringify({ ...SESSION, expiresAt: "soon" }), NOW)).toBeNull();
  });

  it("sends each role to its own area after signing in, and nowhere outside the site", () => {
    expect(homeOf("admin")).toBe("/admin");
    expect(homeOf("applicant")).toBe("/app");
    expect(safeNext("/app/roadmap?x=1", "applicant")).toBe("/app/roadmap?x=1");
    expect(safeNext("/programs/eval", "applicant")).toBe("/programs/eval");
    expect(safeNext("/admin/queue", "admin")).toBe("/admin/queue");
    expect(safeNext("/admin/queue", "applicant")).toBe("/app");
    expect(safeNext("/app", "admin")).toBe("/admin");
    expect(safeNext("/application-forms", "admin")).toBe("/application-forms"); // not the /app area
    for (const evil of ["//evil.example", "https://evil.example", "/\\evil.example", "evil", "/login", "/register?next=/app", "/app\n"]) {
      expect(safeNext(evil, "applicant")).toBe("/app");
    }
    expect(safeNext(null, "admin")).toBe("/admin");
  });
});

function fakeStorage(initial: Record<string, string> = {}) {
  const data = new Map(Object.entries(initial));
  return {
    data,
    getItem: (k: string) => data.get(k) ?? null,
    setItem: (k: string, v: string) => void data.set(k, v),
    removeItem: (k: string) => void data.delete(k),
  };
}

function setup({ stored, me }: { stored?: Session | string; me?: () => unknown }) {
  const storage = fakeStorage(stored ? { [SESSION_KEY]: typeof stored === "string" ? stored : JSON.stringify(stored) } : {});
  const calls: { method: string; path: string; options: { token?: string | null; body?: unknown } }[] = [];
  const timers: { fn: () => void; ms: number }[] = [];
  const client: Client = {
    request: (async (method: string, path: string, options: { token?: string | null; body?: unknown }) => {
      calls.push({ method, path, options });
      if (path === "/auth/me") return me ? me() : API_USER;
      if (path === "/auth/login" || path === "/auth/register") {
        const body = options.body as { password: string };
        if (body.password !== "right password") throw new ApiError(401, "unauthorized", "Incorrect e-mail or password");
        return TOKEN;
      }
      throw new Error("unexpected " + path);
    }) as Client["request"],
  };
  const store = createAuthStore({
    client,
    storage: () => storage,
    now: () => NOW,
    setTimer: (fn, ms) => timers.push({ fn, ms }),
    clearTimer: () => {},
  });
  return { store, storage, calls, timers };
}

describe("auth store", () => {
  it("is loading until it has looked, then a guest when nothing is stored", async () => {
    const { store, calls } = setup({});
    expect(store.getState().status).toBe("loading");
    await store.start();
    expect(store.getState()).toEqual({ status: "guest", session: null });
    expect(calls).toEqual([]);
  });

  it("confirms a stored session with the API and takes the role from the API", async () => {
    const { store, calls } = setup({ stored: SESSION, me: () => ({ ...API_USER, role: "administrator" }) });
    await store.start();
    expect(calls).toEqual([{ method: "get", path: "/auth/me", options: { token: "tok" } }]);
    expect(store.getState().session?.user.role).toBe("admin");
  });

  it("signs out when the API no longer accepts the token (deleted account, new secret)", async () => {
    const { store, storage } = setup({
      stored: SESSION,
      me: () => {
        throw new ApiError(401, "unauthorized", "Invalid or expired token");
      },
    });
    await store.start();
    expect(store.getState().status).toBe("guest");
    expect(storage.data.has(SESSION_KEY)).toBe(false);
  });

  it("keeps the session while the API cannot be reached", async () => {
    const { store } = setup({
      stored: SESSION,
      me: () => {
        throw new ApiError(0, NETWORK_ERROR, "offline");
      },
    });
    await store.start();
    expect(store.getState().session).toEqual(SESSION);
  });

  it("drops an expired or malformed stored session without asking the API", async () => {
    for (const stored of [{ ...SESSION, expiresAt: NOW - 1 }, "garbage"]) {
      const { store, storage, calls } = setup({ stored });
      await store.start();
      expect(store.getState().status).toBe("guest");
      expect(calls).toEqual([]);
      expect(storage.data.has(SESSION_KEY)).toBe(false);
    }
  });

  it("logs in, keeps the session in the tab's storage and ends it when the token expires", async () => {
    const { store, storage, timers } = setup({});
    await store.start();
    const seen: string[] = [];
    store.subscribe(() => seen.push(store.getState().status));
    const session = await store.logIn("a@example.com", "right password");
    expect(session).toEqual(SESSION);
    expect(JSON.parse(storage.data.get(SESSION_KEY)!)).toEqual(SESSION);
    expect(timers.at(-1)?.ms).toBe(SESSION.expiresAt - NOW);
    timers.at(-1)!.fn();
    expect(store.getState().status).toBe("guest");
    expect(storage.data.has(SESSION_KEY)).toBe(false);
    expect(seen).toEqual(["signed-in", "guest"]);
  });

  it("leaves the state alone when the password is wrong", async () => {
    const { store, storage } = setup({});
    await store.start();
    await expect(store.logIn("a@example.com", "wrong")).rejects.toMatchObject({ status: 401 });
    expect(store.getState().status).toBe("guest");
    expect(storage.data.size).toBe(0);
  });

  it("registers through the API and signs out on request", async () => {
    const { store, storage, calls } = setup({});
    await store.register("a@example.com", "right password");
    expect(calls.at(-1)).toMatchObject({ method: "post", path: "/auth/register" });
    expect(store.getState().status).toBe("signed-in");
    store.signOut();
    expect(store.getState()).toEqual({ status: "guest", session: null });
    expect(storage.data.size).toBe(0);
  });

  it("checks the stored session only once", async () => {
    const { store, calls } = setup({ stored: SESSION });
    await Promise.all([store.start(), store.start()]);
    await store.start();
    expect(calls.length).toBe(1);
  });
});

describe("form messages", () => {
  const err = (status: number, extra: Partial<ApiError> = {}) =>
    Object.assign(new ApiError(status, extra.code ?? `http_${status}`, extra.message ?? "API message", null, extra.retryAfter ?? null, extra.detail ?? null));

  it("says what to fix, at the field to fix", () => {
    expect(authMessage(err(401), "login")).toEqual({ field: "password", text: "Incorrect email or password." });
    expect(authMessage(err(409), "register").field).toBe("email");
    expect(authMessage(err(429, { retryAfter: 42 }), "login").text).toBe("Too many attempts. Try again in 42 seconds.");
    expect(authMessage(err(429), "login").text).toContain("Wait a minute");
    expect(authMessage(err(422, { detail: [{ loc: ["body", "email"], msg: "x" }] }), "register")).toEqual({ field: "email", text: "Enter an email address like name@example.com." });
    expect(authMessage(err(422, { detail: [{ loc: ["body", "password"], msg: "x" }] }), "register").text).toContain("8 to 128");
    expect(authMessage(new ApiError(0, NETWORK_ERROR, "x"), "login").text).toContain("Cannot reach Pathly");
    expect(authMessage(err(503), "login").text).toContain("not available");
    expect(authMessage(null, "login").text).toContain("Reload");
  });
});
