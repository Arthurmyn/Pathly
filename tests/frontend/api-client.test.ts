import { describe, expect, it } from "vitest";
import { ApiError, createClient, fillPath, NETWORK_ERROR, queryString } from "@/lib/api/client";

interface Call {
  url: string;
  init: RequestInit;
}

function fakeFetch(respond: (call: Call) => Response | Promise<Response>) {
  const calls: Call[] = [];
  const fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const call = { url: String(input), init: init ?? {} };
    calls.push(call);
    return respond(call);
  }) as typeof globalThis.fetch;
  return { fetch, calls };
}

const json = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });

const USER = { id: 7, email: "a@example.com", role: "applicant", created_at: "2026-12-26T10:00:00Z" };

describe("typed API client", () => {
  it("sends the body as JSON to the base URL and returns the typed answer", async () => {
    const { fetch, calls } = fakeFetch(() => json(200, { access_token: "t", token_type: "bearer", expires_in: 1800, user: USER }));
    const client = createClient({ baseUrl: "https://api.example", fetch });
    const token = await client.request("post", "/auth/login", { body: { email: "a@example.com", password: "secret" } });
    expect(token.user.email).toBe("a@example.com"); // typed: TokenResponse
    expect(calls[0].url).toBe("https://api.example/auth/login");
    expect(calls[0].init.method).toBe("POST");
    expect(JSON.parse(String(calls[0].init.body))).toEqual({ email: "a@example.com", password: "secret" });
    expect((calls[0].init.headers as Record<string, string>)["Content-Type"]).toBe("application/json");
    expect((calls[0].init.headers as Record<string, string>).Authorization).toBeUndefined();
  });

  it("sends the token in the Authorization header, never as a cookie", async () => {
    const { fetch, calls } = fakeFetch(() => json(200, USER));
    await createClient({ baseUrl: "https://api.example", fetch }).request("get", "/auth/me", { token: "abc" });
    expect((calls[0].init.headers as Record<string, string>).Authorization).toBe("Bearer abc");
    expect(calls[0].init.credentials).toBe("omit");
    expect(calls[0].init.body).toBeUndefined();
  });

  it("fills and encodes path parameters", async () => {
    const { fetch, calls } = fakeFetch(() => new Response(null, { status: 204 }));
    const result = await createClient({ baseUrl: "https://api.example/", fetch }).request("delete", "/advisor/conversations/{conversation_id}", {
      path: { conversation_id: 12 },
      token: "t",
    });
    expect(result).toBeUndefined();
    expect(calls[0].url).toBe("https://api.example/advisor/conversations/12");
    expect(fillPath("/x/{id}", { id: "a/b c" })).toBe("/x/a%2Fb%20c");
    expect(() => fillPath("/x/{id}", {})).toThrow("Missing path parameter: id");
  });

  it("builds a query string and skips empty values", () => {
    expect(queryString({ a: 1, b: undefined, c: null, d: ["x", "y"] })).toBe("?a=1&d=x&d=y");
    expect(queryString({})).toBe("");
  });

  it("turns the API's error format into an ApiError", async () => {
    const { fetch } = fakeFetch(() =>
      json(429, { code: "rate_limited", message: "Too many requests", request_id: "req-1", detail: "x" }, { "Retry-After": "42" }),
    );
    const error = await createClient({ baseUrl: "", fetch })
      .request("post", "/auth/login", { body: { email: "a@example.com", password: "p" } })
      .catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 429, code: "rate_limited", message: "Too many requests", requestId: "req-1", retryAfter: 42 });
  });

  it("still gives a useful error when the answer is not JSON", async () => {
    const { fetch } = fakeFetch(() => new Response("<html>Bad gateway</html>", { status: 502, headers: { "X-Request-ID": "r9" } }));
    const error = await createClient({ baseUrl: "", fetch }).request("get", "/auth/me", { token: "t" }).catch((e: unknown) => e);
    expect(error).toMatchObject({ status: 502, code: "http_502", requestId: "r9", retryAfter: null });
  });

  it("reports an unreachable API as a network error with status 0", async () => {
    const { fetch } = fakeFetch(() => {
      throw new TypeError("Failed to fetch");
    });
    const error = await createClient({ baseUrl: "", fetch }).request("get", "/auth/me", { token: "t" }).catch((e: unknown) => e);
    expect(error).toMatchObject({ status: 0, code: NETWORK_ERROR });
  });

  it("rejects what the API does not accept, at compile time", () => {
    const client = createClient({ baseUrl: "", fetch: fakeFetch(() => json(200, {})).fetch });
    const never = () => {
      // @ts-expect-error unknown path
      void client.request("get", "/no/such/path", {});
      // @ts-expect-error the login body needs a password
      void client.request("post", "/auth/login", { body: { email: "a@example.com" } });
      // @ts-expect-error a path parameter is required
      void client.request("delete", "/advisor/conversations/{conversation_id}", { token: "t" });
      // @ts-expect-error /auth/login has no GET
      void client.request("get", "/auth/login", {});
    };
    expect(typeof never).toBe("function"); // compiled, never run
  });
});
