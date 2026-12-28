"use client";

import type { ComponentType } from "react";
import { useI18n } from "@/lib/i18n/store";
import { IconCalendar, IconCap, IconChecklist, IconSeal, IconShieldCheck } from "./icons";

export interface Station {
  title: string;
  text: string;
  icon: ComponentType<{ size?: number }>;
}

/** The five stations of an applicant's admission route, shared by the home page and the sign-up page. */
const ICONS = { profile: IconCap, requirements: IconShieldCheck, gaps: IconChecklist, roadmap: IconCalendar, official: IconSeal } as const;

export function useStations(): Station[] {
  const { m } = useI18n();
  return (Object.keys(ICONS) as (keyof typeof ICONS)[]).map((id) => ({ ...m.route.stations[id], icon: ICONS[id] }));
}

/** Horizontal route on wide screens, vertical on narrow ones. */
export function RouteStrip() {
  const { m } = useI18n();
  const stations = useStations();
  return (
    <ol className="stagger relative grid gap-8 lg:grid-cols-5 lg:gap-6" aria-label={m.route.label}>
      <span className="absolute left-[23px] top-6 h-[calc(100%-3rem)] w-[3px] rounded-full bg-line lg:left-6 lg:right-6 lg:top-[23px] lg:h-[3px] lg:w-auto" aria-hidden="true" />
      {stations.map((s, i) => {
        const Icon = s.icon;
        return (
          <li key={s.title} className="relative flex items-start gap-5 lg:block">
            <span className={`relative z-[1] flex h-12 w-12 shrink-0 items-center justify-center rounded-full border-[3px] ${i === 0 ? "border-primary bg-primary text-primary-fg" : "border-strong bg-sheet text-ink"}`}>
              <Icon size={20} />
            </span>
            <div className="lg:mt-5">
              <p className="text-lg font-medium leading-tight text-heading">{s.title}</p>
              <p className="mt-1.5 max-w-[16rem] text-[15px] leading-snug text-muted">{s.text}</p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
