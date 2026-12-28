"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError } from "@/lib/api/client";
import { authMessage } from "@/lib/auth/messages";
import { safeNext } from "@/lib/auth/session";
import { authStore, useAuth } from "@/lib/auth/store";
import { IconEye, IconEyeOff } from "./icons";
import { Logo } from "./logo";
import { useI18n } from "@/lib/i18n/store";
import { LanguageSwitcher } from "./language-switcher";
import { useStations } from "./route-stations";

const field =
  "w-full rounded-2xl border border-line bg-surface px-4 py-3.5 text-base text-ink outline-none transition-[border-color,box-shadow] duration-150 placeholder:text-muted focus:border-primary focus:shadow-[0_0_0_4px_var(--primary-soft)]";

/** Compact route for narrow screens: five dots with titles, the first ones light up as the form becomes valid. */
function MiniRoute({ progress }: { progress: number }) {
  const { m } = useI18n();
  const stations = useStations();
  return (
    <ol className="mb-6 flex items-start justify-between gap-1 lg:hidden" aria-label={m.auth.yourRoute}>
      {stations.map((st, i) => {
        const Icon = st.icon;
        const lit = i === 0 || (i === 1 && progress >= 1);
        return (
          <li key={st.title} className="relative flex min-w-0 flex-1 flex-col items-center gap-1.5 text-center">
            {i > 0 ? <span className={`absolute right-1/2 top-[15px] h-[2px] w-full -translate-y-1/2 transition-colors duration-300 ${lit ? "bg-primary" : "bg-line"}`} aria-hidden="true" /> : null}
            <span className={`relative z-[1] flex h-[30px] w-[30px] items-center justify-center rounded-full border-2 transition-colors duration-300 ${lit ? "border-primary bg-primary text-primary-fg" : "border-strong bg-surface text-ink"}`}>
              <Icon size={14} />
            </span>
            <span className={`text-[11px] leading-tight ${lit ? "font-semibold text-heading" : "text-muted"}`}>{st.title}</span>
          </li>
        );
      })}
    </ol>
  );
}

/** Where to go after signing in: the `next` page the guard sent us from, if the role may open it. */
function destination(role: "applicant" | "admin"): string {
  return safeNext(new URLSearchParams(window.location.search).get("next"), role);
}

/** Sign up and log in against the API (DIP-58): a short form beside the five stations of the applicant's admission route. */
export function AuthCard({ mode }: { mode: "login" | "register" }) {
  const auth = useAuth();
  const t = useI18n();
  const { m } = t;
  const stations = useStations();
  const router = useRouter();
  const [pending, setPending] = useState(false);
  // Set while this form signs in, so the redirect below does not race the form's own.
  const submitting = useRef(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [error, setError] = useState<{ field: "email" | "password"; text: string } | null>(null);

  const emailOk = /^\S+@\S+\.\S+$/.test(email);
  const passOk = mode === "login" ? password.length > 0 && password.length <= 128 : password.length >= 8 && password.length <= 128;
  // The lit part of the route fills as the form becomes valid: first station, then the line towards the second.
  const progress = (emailOk ? 0.5 : email ? 0.15 : 0) + (passOk ? 0.5 : password ? 0.15 : 0);
  const isRegister = mode === "register";

  // Already signed in (another visit, or the form just succeeded): go on instead of showing the form.
  const signedInRole = auth.session?.user.role;
  useEffect(() => {
    if (signedInRole && !submitting.current) router.replace(destination(signedInRole));
  }, [signedInRole, router]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (pending) return;
    if (!emailOk) return setError({ field: "email", text: m.auth.errors.email });
    if (!passOk) return setError({ field: "password", text: isRegister ? m.auth.errors.newPassword : m.auth.errors.enterPassword });
    setError(null);
    setPending(true);
    submitting.current = true;
    try {
      const session = isRegister ? await authStore.register(email.trim(), password) : await authStore.logIn(email.trim(), password);
      // A new applicant starts with the profile; otherwise back to where the guard sent us from.
      router.replace(isRegister && session.user.role === "applicant" ? "/app/profile" : destination(session.user.role));
    } catch (err) {
      submitting.current = false;
      setError(authMessage(err instanceof ApiError ? err : null, mode, t));
      setPending(false);
    }
  }

  return (
    <div className="grid min-h-screen bg-page lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div className="flex flex-col px-6 py-8 sm:px-12 lg:px-16 lg:py-10 xl:px-24">
        <div className="flex items-center justify-between gap-4">
          <Logo />
          <LanguageSwitcher />
        </div>
        <div className="enter my-auto w-full max-w-[30rem] py-12">
          <div className="mb-6 inline-flex rounded-full border border-line bg-surface p-1 text-sm font-medium" role="tablist" aria-label={m.auth.account}>
            <Link href="/register" role="tab" aria-selected={isRegister} className={`press rounded-full px-4 py-1.5 transition-colors duration-150 ${isRegister ? "bg-primary text-primary-fg" : "text-ink hover:bg-surface-2"}`}>
              {m.auth.signUp}
            </Link>
            <Link href="/login" role="tab" aria-selected={!isRegister} className={`press rounded-full px-4 py-1.5 transition-colors duration-150 ${!isRegister ? "bg-primary text-primary-fg" : "text-ink hover:bg-surface-2"}`}>
              {m.auth.logIn}
            </Link>
          </div>
          <MiniRoute progress={progress} />
          <h1 className="mt-8 text-balance text-[clamp(2rem,4.2vw,2.9rem)] font-medium leading-[1.04] tracking-[-0.025em] text-heading">
            {isRegister ? m.auth.registerTitle : m.auth.loginTitle}
          </h1>
          <p className="mt-4 max-w-[26rem] text-[17px] leading-relaxed text-muted">
            {isRegister ? m.auth.registerLead : m.auth.loginLead}
          </p>

          <form onSubmit={submit} className="mt-9 space-y-5" noValidate>
            <div>
              <label htmlFor="email" className="mb-2 block text-sm font-medium">{m.auth.email}</label>
              <input id="email" type="email" autoComplete="email" inputMode="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@example.com" aria-invalid={error?.field === "email"} aria-describedby={error?.field === "email" ? "auth-error" : undefined} className={field} />
            </div>
            <div>
              <label htmlFor="password" className="mb-2 block text-sm font-medium">{m.auth.password}</label>
              <div className="relative">
                <input id="password" type={show ? "text" : "password"} autoComplete={isRegister ? "new-password" : "current-password"} value={password} onChange={(e) => setPassword(e.target.value)} placeholder={isRegister ? m.auth.newPasswordHint : m.auth.passwordHint} aria-invalid={error?.field === "password"} aria-describedby={error?.field === "password" ? "auth-error" : undefined} className={`${field} pr-12`} />
                <button type="button" onClick={() => setShow((v) => !v)} aria-pressed={show} aria-label={show ? m.auth.hidePassword : m.auth.showPassword} className="press absolute right-2 top-1/2 -translate-y-1/2 rounded-full p-2 text-muted transition-colors hover:bg-surface-2 hover:text-ink">
                  {show ? <IconEyeOff size={18} /> : <IconEye size={18} />}
                </button>
              </div>
            </div>
            {error ? (
              <p id="auth-error" role="alert" className="slide-down text-sm font-medium" style={{ color: "var(--danger)" }}>{error.text}</p>
            ) : null}
            <button type="submit" disabled={pending} aria-busy={pending} className="btn w-full rounded-full bg-primary px-6 py-4 text-base font-semibold text-primary-fg hover:bg-primary-hover disabled:cursor-wait disabled:opacity-70">
              {pending ? (isRegister ? m.auth.creating : m.auth.loggingIn) : isRegister ? m.auth.create : m.auth.logIn}
            </button>
          </form>

          <p className="mt-8 border-t border-line pt-6 text-sm text-muted">
            {isRegister ? (
              <>{m.auth.haveAccount} <Link href="/login" className="font-semibold text-primary underline-offset-2 hover:underline">{m.auth.logIn}</Link></>
            ) : (
              <>{m.auth.newHere} <Link href="/register" className="font-semibold text-primary underline-offset-2 hover:underline">{m.auth.createAccount}</Link></>
            )}
          </p>
        </div>
        <p className="text-xs text-muted">{m.auth.footer}</p>
      </div>

      <aside aria-label={m.auth.yourRoute} className="relative hidden p-4 lg:block">
        <div className="relative flex h-full flex-col rounded-[32px] border border-line bg-sheet px-14 py-16 shadow-[var(--shadow)] xl:px-20">
          <h2 className="max-w-[18rem] text-[1.35rem] font-medium leading-snug text-heading">{m.auth.routeHeading}</h2>
          <ol className="relative mt-12 flex flex-1 flex-col justify-between pb-6 pl-0">
            <span className="absolute left-[23px] top-6 bottom-12 w-[3px] rounded-full bg-line" aria-hidden="true" />
            <span
              className="absolute left-[23px] top-6 bottom-12 w-[3px] origin-top rounded-full bg-primary transition-transform duration-500 ease-[var(--ease-out)]"
              style={{ transform: `scaleY(${Math.min(progress, 1) * 0.25})` }}
              aria-hidden="true"
            />
            {stations.map((s, i) => {
              const Icon = s.icon;
              const lit = i === 0 || (i === 1 && progress >= 1);
              return (
                <li key={s.title} className="enter relative flex items-start gap-6" style={{ animationDelay: `${i * 60}ms` }}>
                  <span
                    className={`relative z-[1] flex h-12 w-12 shrink-0 items-center justify-center rounded-full border-[3px] transition-colors duration-300 ${lit ? "border-primary bg-primary text-primary-fg" : "border-strong bg-surface text-ink"}`}
                  >
                    <Icon size={20} />
                  </span>
                  <div className="pt-1">
                    <p className={`text-[1.3rem] leading-tight ${lit ? "font-semibold text-heading" : "font-medium text-muted"}`}>{s.title}</p>
                    <p className="mt-1.5 max-w-[26rem] text-base leading-snug text-muted">{s.text}</p>
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      </aside>
    </div>
  );
}
