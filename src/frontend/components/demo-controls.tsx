"use client";

import { DEMO_TODAY } from "@/lib/dates";
import { useI18n } from "@/lib/i18n/store";
import { useAppState } from "./app-state";
import { Button, Card, CardLabel } from "./ui";

/** Demo-only controls: move the date to see records go Stale, or reset the demo data. */
export function DemoControls() {
  const { today, setToday, resetDemo, ready } = useAppState();
  const { m, f, date } = useI18n();
  const d = m.demo;
  return (
    <Card>
      <CardLabel>{d.title}</CardLabel>
      <p className="mt-2 text-sm text-muted">{d.status}</p>
      <p className="mt-2 text-sm text-muted">{d.text}</p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 text-sm font-medium">
          {d.today}
          <input
            type="date"
            value={today}
            onChange={(e) => e.target.value && setToday(e.target.value)}
            disabled={!ready}
            aria-label={d.date}
            className="rounded-lg border border-line bg-bg px-2 py-1.5 text-sm"
          />
        </label>
        {today !== DEMO_TODAY ? <Button variant="secondary" onClick={() => setToday(DEMO_TODAY)}>{f(d.back, { date: date(DEMO_TODAY) })}</Button> : null}
        <Button variant="ghost" onClick={resetDemo}>{d.reset}</Button>
      </div>
    </Card>
  );
}
