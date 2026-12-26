"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { homeOf } from "@/lib/auth/session";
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
        {guest ? "Redirecting to log in…" : "Loading…"}
      </div>
    );
  }
  if (state.role === role) return <>{children}</>;

  const area = role === "admin" ? "administrator" : "applicant";
  const mine = state.role === "admin" ? "administrator" : "applicant";
  return (
    <div className="mx-auto max-w-lg px-4 py-16">
      <Card>
        <h1 className="text-xl font-semibold">This area is not available for your role</h1>
        <p className="mt-2 text-muted">
          You are signed in as {state.account?.email ?? `an ${mine}`} ({mine}). The {area} area is only for {area}s.
        </p>
        <div className="mt-5 flex flex-wrap gap-2">
          <LinkButton href={homeOf(state.role === "admin" ? "admin" : "applicant")}>Go to your area</LinkButton>
          <Button variant="secondary" onClick={() => state.signOut()}>Log out</Button>
        </div>
      </Card>
    </div>
  );
}
