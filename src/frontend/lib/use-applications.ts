"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError } from "./api/client";
import { useAuth } from "./auth/store";
import { listApplications, type Application } from "./tracker-api";

export type Applications =
  | { status: "loading" }
  | { status: "signed-out" }
  | { status: "error"; message: string }
  | { status: "ready"; items: Application[] };

export function messageOf(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}

/** The signed-in applicant's applications from the API; `replace` swaps one after a change, `reload` reads again. */
export function useApplications(): { state: Applications; token: string | null; reload: () => void; replace: (a: Application) => void; remove: (id: number) => void } {
  const auth = useAuth();
  const token = auth.session?.token ?? null;
  const [attempt, setAttempt] = useState(0);
  const key = `${attempt}#${token ?? ""}`;
  const [answer, setAnswer] = useState<{ key: string; state: Applications } | null>(null);

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    listApplications(token, undefined, controller.signal).then(
      (items) => !controller.signal.aborted && setAnswer({ key, state: { status: "ready", items } }),
      // An empty message means the API gave none; the screen shows its own text in the chosen language.
      (e) => !controller.signal.aborted && setAnswer({ key, state: { status: "error", message: messageOf(e, "") } }),
    );
    return () => controller.abort();
  }, [token, key]);

  const patch = (f: (items: Application[]) => Application[]) =>
    setAnswer((a) => (a && a.state.status === "ready" ? { key: a.key, state: { status: "ready", items: f(a.state.items) } } : a));
  const replace = useCallback((app: Application) => patch((items) => items.map((i) => (i.id === app.id ? app : i))), []);
  const remove = useCallback((id: number) => patch((items) => items.filter((i) => i.id !== id)), []);

  const state: Applications = auth.status === "loading" ? { status: "loading" } : !token ? { status: "signed-out" } : answer?.key === key ? answer.state : { status: "loading" };
  return { state, token, reload: () => setAttempt((n) => n + 1), replace, remove };
}
