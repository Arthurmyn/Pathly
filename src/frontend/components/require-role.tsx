"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { homeOf } from "@/lib/auth/session";
import { useI18n } from "@/lib/i18n/store";
import { Role, useAppState } from "./app-state";
import { Button, Card, LinkButton } from "./ui";

/**
 * Route guard by role (FR-01, DIP-58). A guest is sent to the log-in page and comes back here
 * afterwards; a signed-in account of the other role is told the area is not theirs. This only
 * decides what the browser shows: the API checks the token and the role on every request (401,
 * 403), so the guard is not the security boundary.
 */
export function RequireRole({ role, children }: { role: Exclude<Role, "guest">; children: ReactNode }) {
  const state = useAppState();
  const router = useRouter();
  const { m, f } = useI18n();
  const g = m.guard;
  const pathname = usePathname();
  const guest = state.ready && state.role === "guest";

  useEffect(() => {
    if (!guest) return;
    const here = `${pathname}${window.location.search}`;
    router.replace(`/login?next=${encodeURIComponent(here)}`);
  }, [guest, pathname, router]);

  if (!state.ready || guest) {
    return (
      <div className="p-8 text-sm text-muted" role="status" aria-busy="true">
        {guest ? g.redirecting : m.common.loading}
      </div>
    );
  }
  if (state.role === role) return <>{children}</>;

  const area = role === "admin" ? g.administrator : g.applicant;
  const mine = state.role === "admin" ? g.administrator : g.applicant;
  return (
    <div className="mx-auto max-w-lg px-4 py-16">
      <Card>
        <h1 className="text-xl font-semibold">{g.title}</h1>
        <p className="mt-2 text-muted">
          {f(g.text, { who: state.account?.email ?? f(g.someone, { mine }), mine, area })}
        </p>
        <div className="mt-5 flex flex-wrap gap-2">
          <LinkButton href={homeOf(state.role === "admin" ? "admin" : "applicant")}>{g.home}</LinkButton>
          <Button variant="secondary" onClick={() => state.signOut()}>{m.shell.signOut}</Button>
        </div>
      </Card>
    </div>
  );
}
