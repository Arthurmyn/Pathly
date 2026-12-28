"use client";

import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { specialities } from "@/lib/specialities";
import { programs } from "@/lib/catalogue";
import { useI18n } from "@/lib/i18n/store";
import { Catalogue } from "./catalogue";
import { PillTabs } from "./pill-tabs";
import { SpecialitiesBrowser } from "./specialities-browser";

type Tab = "programmes" | "specialities";

/** Programmes with requirements, and the Bolashak priority specialities, on one page. */
export function ProgrammesHub() {
  const params = useSearchParams();
  const { m } = useI18n();
  // Open the specialities while no programme is loaded, so the page is not empty.
  const wanted = params.get("tab") ?? (programs.length ? "programmes" : "specialities");
  const [tab, setTab] = useState<Tab>(wanted === "specialities" ? "specialities" : "programmes");
  return (
    <div>
      <div className="mb-5">
        <PillTabs<Tab>
          label={m.catalogue.sections}
          value={tab}
          onChange={setTab}
          tabs={[
            { id: "programmes", label: m.catalogue.withRequirements, count: programs.length },
            { id: "specialities", label: m.catalogue.bolashak, count: specialities.length },
          ]}
        />
      </div>
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === "programmes" ? <Catalogue /> : <SpecialitiesBrowser />}
      </div>
    </div>
  );
}
