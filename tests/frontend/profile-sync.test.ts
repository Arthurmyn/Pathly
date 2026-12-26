import { describe, expect, it } from "vitest";
import { ApiError, NETWORK_ERROR, type Client } from "@/lib/api/client";
import type { ApiProfile } from "@/lib/profile-api";
import { createProfileLoader } from "@/lib/profile-sync";

interface Call {
  path: string;
  token: string | null | undefined;
  resolve: (value: ApiProfile) => void;
  reject: (error: unknown) => void;
}

function fakeClient() {
  const calls: Call[] = [];
  const client = {
    request: (_method: string, path: string, options: { token?: string | null }) =>
      new Promise((resolve, reject) => calls.push({ path, token: options.token, resolve, reject })),
  } as unknown as Client;
  return { client, calls };
}

function setup() {
  const { client, calls } = fakeClient();
  const applied: [ApiProfile, number][] = [];
  const loader = createProfileLoader({ client, apply: (p, id) => applied.push([p, id]) });
  return { loader, calls, applied };
}

const flush = () => new Promise((r) => setTimeout(r, 0));

describe("profile loader", () => {
  it("loads the profile once per account with the account's token", async () => {
    const { loader, calls, applied } = setup();
    loader.ensure("tok-7", 7);
    loader.ensure("tok-7", 7);
    expect(calls).toHaveLength(1);
    expect(calls[0]).toMatchObject({ path: "/profile", token: "tok-7" });
    expect(loader.getState()).toEqual({ accountId: 7, status: "loading", error: null });

    calls[0].resolve({ field: "Data Science" });
    await flush();
    expect(applied).toEqual([[{ field: "Data Science" }, 7]]);
    expect(loader.getState().status).toBe("loaded");
    loader.ensure("tok-7", 7);
    expect(calls).toHaveLength(1);
  });

  it("keeps the error and does not retry by itself", async () => {
    const { loader, calls } = setup();
    loader.ensure("tok", 7);
    calls[0].reject(new ApiError(0, NETWORK_ERROR, "offline"));
    await flush();
    expect(loader.getState()).toMatchObject({ status: "error", error: { code: NETWORK_ERROR } });
    loader.ensure("tok", 7);
    expect(calls).toHaveLength(1);
    loader.retry("tok", 7);
    expect(calls).toHaveLength(2);
    expect(loader.getState().status).toBe("loading");
  });

  it("turns an unexpected failure into a network error", async () => {
    const { loader, calls } = setup();
    loader.ensure("tok", 7);
    calls[0].reject(new TypeError("boom"));
    await flush();
    expect(loader.getState().error?.code).toBe(NETWORK_ERROR);
  });

  it("drops an answer for an account that is no longer signed in", async () => {
    const { loader, calls, applied } = setup();
    loader.ensure("tok-7", 7);
    loader.ensure("tok-8", 8);
    expect(calls).toHaveLength(2);
    calls[0].resolve({ field: "of account 7" });
    await flush();
    expect(applied).toEqual([]);
    expect(loader.getState()).toMatchObject({ accountId: 8, status: "loading" });

    loader.reset();
    calls[1].resolve({ field: "of account 8" });
    await flush();
    expect(applied).toEqual([]);
    expect(loader.getState().status).toBe("idle");
  });
});
