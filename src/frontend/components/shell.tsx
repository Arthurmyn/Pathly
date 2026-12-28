"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type ComponentType, type ReactNode } from "react";
import { api } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";
import { useAllProgrammes } from "@/lib/use-catalogue";
import { useWorkspace } from "@/lib/use-workspace";
import { attentionCount } from "@/lib/workspace";
import { buildNotices, type Notice } from "@/lib/notifications";
import { useI18n } from "@/lib/i18n/store";
import type { Messages } from "@/lib/i18n/messages";
import { useAppState, useServerProfile, type Role } from "./app-state";
import { LanguageSwitcher } from "./language-switcher";
import {
  IconBell,
  IconBook,
  IconChat,
  IconChecklist,
  IconClock,
  IconCap,
  IconCompass,
  IconDatabase,
  IconHome,
  IconInfo,
  IconLayers,
  IconLogout,
  IconMenu,
  IconRoute,
  IconSearch,
  IconSettings,
  IconSidebar,
  IconUser,
  IconX,
} from "./icons";
import { Logo } from "./logo";
import { NotificationsMenu } from "./notifications-menu";
import { setSettingsQuery, useSettingsQuery } from "@/lib/search-store";
import { RequireRole } from "./require-role";

export type Area = "public" | "app" | "admin";

interface NavItem {
  href: string;
  label: string;
  icon: ComponentType<{ size?: number }>;
  exact?: boolean;
  badge?: number;
}
interface NavGroup {
  label: string;
  items: NavItem[];
}

function navFor(area: Area, role: Role, queueCount: number, m: Messages): NavGroup[] {
  if (area === "admin") {
    return [
      {
        label: m.nav.groups.data,
        items: [
          { href: "/admin", label: m.nav.overview, icon: IconHome, exact: true },
          { href: "/admin/queue", label: m.nav.queue, icon: IconDatabase, badge: queueCount },
          { href: "/admin/programmes", label: m.nav.programmes, icon: IconLayers },
          { href: "/admin/audit-log", label: m.nav.auditLog, icon: IconClock },
          { href: "/admin/users", label: m.nav.users, icon: IconUser },
        ],
      },
      { label: m.nav.groups.site, items: [{ href: "/", label: m.nav.publicSite, icon: IconCompass, exact: true }] },
    ];
  }
  if (area === "app" || role === "applicant") {
    return [
      {
        label: m.nav.groups.plan,
        items: [
          { href: "/app", label: m.nav.dashboard, icon: IconHome, exact: true },
          { href: "/app/roadmap", label: m.nav.roadmap, icon: IconChecklist },
          { href: "/app/applications", label: m.nav.applications, icon: IconRoute },
          { href: "/programs", label: m.nav.programmes, icon: IconLayers },
          { href: "/institutions", label: m.nav.institutions, icon: IconCap },
        ],
      },
      {
        label: m.nav.groups.assistant,
        items: [
          { href: "/app/advisor", label: m.nav.advisor, icon: IconChat },
          { href: "/app/onboarding", label: m.nav.onboarding, icon: IconInfo },
        ],
      },
      {
        label: m.nav.groups.account,
        items: [
          { href: "/app/profile", label: m.nav.profile, icon: IconUser },
          { href: "/app/settings", label: m.nav.settings, icon: IconSettings },
        ],
      },
    ];
  }
  const groups: NavGroup[] = [
    {
      label: m.nav.groups.explore,
      items: [
        { href: "/", label: m.nav.home, icon: IconHome, exact: true },
        { href: "/programs", label: m.nav.programmes, icon: IconLayers },
        { href: "/institutions", label: m.nav.institutions, icon: IconCap },
        { href: "/how-it-works", label: m.nav.howItWorks, icon: IconBook },
      ],
    },
  ];
  if (role === "admin") groups.push({ label: m.nav.groups.admin, items: [{ href: "/admin", label: m.nav.adminPanel, icon: IconDatabase, exact: true }] });
  else
    groups.push({
      label: m.nav.groups.account,
      items: [
        { href: "/login", label: m.nav.logIn, icon: IconUser },
        { href: "/register", label: m.nav.getStarted, icon: IconRoute },
      ],
    });
  return groups;
}

interface Crumb {
  label: string;
  href?: string;
}

const staticCrumbs = (m: Messages): { [path: string]: Crumb[] } => ({
  "/": [{ label: m.nav.home }],
  "/programs": [{ label: m.nav.home, href: "/" }, { label: m.nav.programmes }],
  "/institutions": [{ label: m.nav.home, href: "/" }, { label: m.nav.institutions }],
  "/how-it-works": [{ label: m.nav.home, href: "/" }, { label: m.nav.howItWorks }],
  "/login": [{ label: m.nav.home, href: "/" }, { label: m.nav.logIn }],
  "/register": [{ label: m.nav.home, href: "/" }, { label: m.nav.getStarted }],
  "/privacy": [{ label: m.nav.home, href: "/" }, { label: m.nav.privacy }],
  "/app": [{ label: m.nav.workspace, href: "/app" }, { label: m.nav.dashboard }],
  "/app/profile": [{ label: m.nav.workspace, href: "/app" }, { label: m.nav.profile }],
  "/app/settings": [{ label: m.nav.workspace, href: "/app" }, { label: m.nav.settings }],
  "/app/onboarding": [{ label: m.nav.workspace, href: "/app" }, { label: m.nav.onboarding }],
  "/app/advisor": [{ label: m.nav.workspace, href: "/app" }, { label: m.nav.advisor }],
  "/app/roadmap": [{ label: m.nav.workspace, href: "/app" }, { label: m.nav.roadmap }],
  "/app/applications": [{ label: m.nav.workspace, href: "/app" }, { label: m.nav.applications }],
  "/admin": [{ label: m.nav.groups.admin, href: "/admin" }, { label: m.nav.overview }],
  "/admin/queue": [{ label: m.nav.groups.admin, href: "/admin" }, { label: m.nav.queue }],
  "/admin/audit-log": [{ label: m.nav.groups.admin, href: "/admin" }, { label: m.nav.auditLog }],
  "/admin/programmes": [{ label: m.nav.groups.admin, href: "/admin" }, { label: m.nav.programmes }],
  "/admin/users": [{ label: m.nav.groups.admin, href: "/admin" }, { label: m.nav.users }],
});

/** Names of the programmes and universities the API lists, by slug and by university id. */
interface Names { programmes: Map<string, string>; universities: Map<string, string> }

function crumbsFor(pathname: string, m: Messages, names: Names): Crumb[] {
  const path = pathname.replace(/\/$/, "") || "/";
  const known = staticCrumbs(m)[path];
  if (known) return known;
  const parts = path.split("/").filter(Boolean);
  if (parts[0] === "programs" && parts[1]) {
    return [{ label: m.nav.home, href: "/" }, { label: m.nav.programmes, href: "/programs" }, { label: names.programmes.get(parts[1]) ?? parts[1] }];
  }
  if (parts[0] === "institutions" && parts[1]) {
    return [{ label: m.nav.home, href: "/" }, { label: m.nav.institutions, href: "/institutions" }, { label: names.universities.get(parts[1]) ?? parts[1] }];
  }
  if (parts[0] === "app" && parts[1] === "applications" && parts[2]) {
    return [{ label: m.nav.workspace, href: "/app" }, { label: m.nav.applications, href: "/app/applications" }, { label: names.programmes.get(parts[2]) ?? parts[2] }];
  }
  if (parts[0] === "admin" && parts[1] === "requirements" && parts[2]) {
    return [{ label: m.nav.groups.admin, href: "/admin" }, { label: m.nav.queue, href: "/admin/queue" }, { label: m.nav.requirement }];
  }
  if (parts[0] === "admin" && parts[1] === "programmes" && parts[2]) {
    return [{ label: m.nav.groups.admin, href: "/admin" }, { label: m.nav.programmes, href: "/admin/programmes" }, { label: m.nav.programme }];
  }
  return [{ label: m.nav.home, href: "/" }, { label: parts[parts.length - 1] ?? "" }];
}

function SidebarNav({ groups, onNavigate, collapsed = false }: { groups: NavGroup[]; onNavigate?: () => void; collapsed?: boolean }) {
  const pathname = usePathname();
  const { m } = useI18n();
  return (
    <nav aria-label={m.shell.mainNav} className={collapsed ? "space-y-4" : "space-y-7"}>
      {groups.map((g) => (
        <div key={g.label}>
          {collapsed ? <div className="mx-2 mb-2 h-px bg-line" aria-hidden="true" /> : <p className="mb-2 text-[11px] font-medium uppercase tracking-[0.08em] text-muted">{g.label}</p>}
          <ul className="space-y-0.5">
            {g.items.map((n) => {
              const active = n.exact ? pathname === n.href : pathname === n.href || pathname.startsWith(n.href + "/");
              const Icon = n.icon;
              return (
                <li key={n.href} className="relative">
                  {active ? <span className={`absolute ${collapsed ? "-left-3" : "-left-5"} top-1/2 h-7 w-[3px] -translate-y-1/2 rounded-r-full bg-[var(--nav-line)]`} aria-hidden="true" /> : null}
                  <Link
                    href={n.href}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    title={collapsed ? n.label : undefined}
                    aria-label={collapsed ? n.label : undefined}
                    className={`relative flex items-center gap-3 rounded-xl px-2 py-2 text-[15px] transition-colors duration-150 ${collapsed ? "justify-center" : ""} ${active ? "font-semibold text-[var(--nav-active)]" : "text-ink hover:bg-surface-2"}`}
                  >
                    <Icon size={19} />
                    {collapsed ? null : <span className="flex-1">{n.label}</span>}
                    {n.badge ? (
                      collapsed ? <span className="absolute right-1 top-1 h-2 w-2 rounded-full bg-primary" aria-hidden="true" /> : <span className="rounded-full bg-primary px-2 text-[11px] font-semibold leading-5 text-primary-fg">{n.badge}</span>
                    ) : null}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function SidebarFooter({ role, onSignOut, collapsed = false }: { role: Role; onSignOut: () => void; collapsed?: boolean }) {
  const { m } = useI18n();
  if (role === "guest") return <div className="mt-auto" />;
  return (
    <div className="mt-auto pt-8 text-sm">
      <button
        type="button"
        onClick={onSignOut}
        title={collapsed ? m.shell.signOut : undefined}
        aria-label={collapsed ? m.shell.signOut : undefined}
        className={`flex w-full items-center gap-3 rounded-xl px-2 py-2 text-ink transition-colors duration-150 hover:bg-surface-2 ${collapsed ? "justify-center" : ""}`}
      >
        <IconLogout size={19} /> {collapsed ? null : m.shell.signOut}
      </button>
    </div>
  );
}

function Topbar({ role, email, onMenu, attention, notices, names }: { role: Role; email: string | null; onMenu: () => void; attention: number; notices: Notice[]; names: Names }) {
  const pathname = usePathname();
  const { m, p } = useI18n();
  const crumbs = crumbsFor(pathname, m, names);
  const onSettings = pathname.startsWith("/app/settings");
  const q = useSettingsQuery();

  const bellHref = role === "admin" ? "/admin/queue" : "/app";
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 px-5 pb-3 pt-5 md:px-8">
      <div className="flex min-w-0 items-center gap-3">
        <button type="button" onClick={onMenu} className="press rounded-full border border-line bg-surface p-2 md:hidden" aria-label={m.shell.openMenu}>
          <IconMenu size={18} />
        </button>
        <nav aria-label={m.shell.breadcrumb} className="min-w-0 text-[13px] text-muted">
          <ol className="flex flex-wrap items-center gap-x-2">
            {crumbs.map((c, i) => (
              <li key={i} className="flex items-center gap-2">
                {i > 0 ? <span aria-hidden="true">/</span> : null}
                {c.href && i < crumbs.length - 1 ? (
                  <Link href={c.href} className="hover:text-ink">{c.label}</Link>
                ) : (
                  <span aria-current={i === crumbs.length - 1 ? "page" : undefined} className={i === crumbs.length - 1 ? "font-semibold text-ink" : ""}>{c.label}</span>
                )}
              </li>
            ))}
          </ol>
        </nav>
      </div>
      <div className="flex items-center gap-2">
        {/* On Settings the search box needs the room on small screens; the page has its own Language section. */}
        <div className={onSettings ? "hidden lg:block" : undefined}><LanguageSwitcher /></div>
        {onSettings ? (
          <div role="search" className="flex w-32 min-w-0 shrink items-center gap-2 rounded-full bg-surface-2 px-3 py-2 sm:w-64 sm:px-4">
            <IconSearch size={16} />
            <input value={q} onChange={(e) => setSettingsQuery(e.target.value)} aria-label={m.shell.searchSettings} placeholder={m.shell.searchSettingsPlaceholder} className="min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-muted" />
          </div>
        ) : null}
        {role === "guest" ? (
          <>
            <Link href="/login" className="hidden rounded-full px-3 py-2 text-sm font-semibold hover:bg-surface-2 sm:inline-flex">{m.nav.logIn}</Link>
            <Link href="/register" className="rounded-full bg-primary px-4 py-2 text-sm font-semibold text-primary-fg hover:bg-primary-hover">{m.nav.getStarted}</Link>
          </>
        ) : (
          <>
            {role === "admin" ? (
              <Link href={bellHref} className="relative rounded-full p-2 hover:bg-surface-2" aria-label={attention > 0 ? p(attention, m.shell.attention) : m.nav.queue}>
                <IconBell size={19} />
                {attention > 0 ? <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-primary ring-2 ring-sheet" aria-hidden="true" /> : null}
              </Link>
            ) : (
              <NotificationsMenu notices={notices} />
            )}
            {role === "applicant" ? (
              <Link href="/app/settings" className={`rounded-full p-2 hover:bg-surface-2 ${onSettings ? "text-[var(--nav-active)]" : ""}`} aria-label={m.nav.settings} aria-current={onSettings ? "page" : undefined}>
                <IconSettings size={19} />
              </Link>
            ) : null}
            <Link href={role === "admin" ? "/admin" : "/app/profile"} aria-label={`${role === "admin" ? m.shell.administrator : m.nav.profile}${email ? `: ${email}` : ""}`} title={email ?? undefined} className="flex h-9 w-9 items-center justify-center rounded-full bg-primary text-sm font-semibold uppercase text-primary-fg">
              {email ? email[0] : role === "admin" ? "A" : "Y"}
            </Link>
          </>
        )}
      </div>
    </div>
  );
}

/** Application frame: window background, sidebar with grouped navigation, rounded main sheet with top bar. */
export function Shell({ area, children }: { area: Area; children: ReactNode }) {
  const state = useAppState();
  // Every page of a signed-in applicant reads the profile kept by the API (DIP-59).
  useServerProfile();
  const [open, setOpen] = useState(false);
  const [closing, setClosing] = useState(false);
  const t = useI18n();
  const { m } = t;
  const drawer = useRef<HTMLDivElement>(null);
  const menuButton = useRef<HTMLElement | null>(null);
  const role = state.ready ? state.role : "guest";
  const collapsed = state.ready && state.collapsed;

  const queueCount = useQueueCount(role === "admin");
  const [workspace] = useWorkspace(role === "applicant");
  const cards = workspace.status === "ready" ? workspace.data : [];
  const attention = role === "admin" ? queueCount : cards.reduce((n, c) => n + attentionCount(c), 0);

  const [catalogue] = useAllProgrammes();
  const names = useMemo<Names>(() => {
    const entries = catalogue.status === "ready" ? catalogue.data : [];
    return {
      programmes: new Map(entries.map((e) => [e.program.slug, e.program.name])),
      universities: new Map(entries.map((e) => [e.university.id, e.university.name])),
    };
  }, [catalogue]);

  // What the pilot dataset holds now, counted from the API's answer.
  const counts = useMemo(() => {
    const entries = catalogue.status === "ready" ? catalogue.data : [];
    return {
      programmes: entries.length,
      universities: new Set(entries.map((e) => e.university.id)).size,
      verified: entries.reduce((n, e) => n + e.verified, 0),
      total: entries.reduce((n, e) => n + e.total, 0),
    };
  }, [catalogue]);

  const notices = useMemo(
    () => (role === "applicant" ? buildNotices({ profile: state.profile, cards, today: state.today, settings: state.settings }, t) : []),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [role, state.profile, workspace, state.today, state.settings, t],
  );
  const groups = navFor(area, role, queueCount, m);
  // The drawer leaves the way it came (slides back to the left) before it is removed.
  const closeDrawer = () => {
    setClosing(true);
    setTimeout(() => {
      setOpen(false);
      setClosing(false);
    }, 200);
  };
  // The open menu is modal: focus moves into it, Tab stays inside, Escape closes it, and focus goes back to the button.
  useEffect(() => {
    if (!open) return;
    menuButton.current = document.activeElement as HTMLElement | null;
    const panel = drawer.current;
    const focusable = () => Array.from(panel?.querySelectorAll<HTMLElement>("a[href], button:not([disabled])") ?? []);
    focusable()[0]?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        closeDrawer();
      } else if (e.key === "Tab") {
        const items = focusable();
        if (items.length === 0) return;
        const first = items[0];
        const last = items[items.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      menuButton.current?.focus();
    };
  }, [open]);
  const inner = (
    <div className="flex min-h-screen bg-page">
      <a href="#content" className="skip-link">{m.shell.skip}</a>
      <aside className={`sticky top-0 hidden h-screen shrink-0 flex-col overflow-y-auto py-6 transition-[width] duration-200 md:flex ${collapsed ? "w-[4.5rem] px-3" : "w-64 px-5"}`} aria-label={m.shell.sidebar}>
        <div className={`mb-9 flex ${collapsed ? "flex-col items-center gap-4" : "items-center justify-between px-2"}`}>
          <Logo href={area === "admin" ? "/admin" : role === "applicant" ? "/app" : "/"} compact={collapsed} />
          <button
            type="button"
            onClick={() => state.setCollapsed(!collapsed)}
            aria-label={collapsed ? m.shell.expandSidebar : m.shell.collapseSidebar}
            aria-expanded={!collapsed}
            title={collapsed ? m.shell.expandSidebar : m.shell.collapseSidebar}
            className="press rounded-full p-2 text-muted hover:bg-surface-2 hover:text-ink"
          >
            <IconSidebar size={18} />
          </button>
        </div>
        <SidebarNav groups={groups} collapsed={collapsed} />
        <SidebarFooter role={role} onSignOut={state.signOut} collapsed={collapsed} />
      </aside>

      {open ? (
        <div className="fixed inset-0 z-30 md:hidden" role="dialog" aria-modal="true" aria-label={m.shell.menu} data-closing={closing}>
          <button type="button" className="drawer-overlay absolute inset-0 bg-black/40" aria-label={m.shell.closeMenu} onClick={closeDrawer} />
          <div ref={drawer} className="drawer-panel absolute inset-y-0 left-0 flex w-72 flex-col overflow-y-auto bg-page px-6 py-6">
            <div className="mb-8 flex items-center justify-between">
              <Logo href="/" />
              <button type="button" onClick={closeDrawer} className="press rounded-full border border-line bg-surface p-2" aria-label={m.shell.closeMenu}><IconX size={16} /></button>
            </div>
            <SidebarNav groups={groups} onNavigate={closeDrawer} />
            <SidebarFooter role={role} onSignOut={() => { state.signOut(); closeDrawer(); }} />
          </div>
        </div>
      ) : null}

      <div className="min-w-0 flex-1 p-0 md:p-3 md:pl-0">
        <div className="min-h-screen rounded-none bg-sheet md:min-h-[calc(100vh-1.5rem)] md:rounded-[28px] md:border md:border-line/70 md:shadow-[var(--shadow)]">
          <Topbar role={role} email={state.account?.email ?? null} onMenu={() => setOpen(true)} attention={attention} notices={notices} names={names} />
          <main id="content" tabIndex={-1} className="px-5 pb-8 pt-3 outline-none md:px-8">{children}</main>
          <footer className="border-t border-line px-5 py-4 text-xs text-muted md:px-8">
            <p>{m.shell.footer}</p>
            <p className="mt-2" data-provenance>
              {m.shell.provenance}
              {catalogue.status === "ready" && catalogue.data.length > 0 ? ` ${t.f(m.shell.provenanceCounts, counts)}` : ""}
            </p>
          </footer>
        </div>
      </div>
    </div>
  );

  if (area === "app") return <RequireRole role="applicant">{inner}</RequireRole>;
  if (area === "admin") return <RequireRole role="admin">{inner}</RequireRole>;
  return inner;
}

/** Records waiting in the verification queues, from the API, read again on every page; 0 for other roles or on an error. */
function useQueueCount(admin: boolean): number {
  const token = useAuth().session?.token ?? null;
  const pathname = usePathname();
  const [count, setCount] = useState<{ token: string | null; n: number } | null>(null);
  useEffect(() => {
    if (!admin || !token) return;
    const controller = new AbortController();
    api.request("get", "/admin/queue", { token, query: { limit: 1 }, signal: controller.signal }).then(
      (q) => setCount({ token, n: Object.values(q.counts as Record<string, number>).reduce((a, b) => a + b, 0) }),
      () => undefined, // the badge is a hint; the queue page shows the error
    );
    return () => controller.abort();
  }, [admin, token, pathname]);
  return admin && count && count.token === token ? count.n : 0;
}
