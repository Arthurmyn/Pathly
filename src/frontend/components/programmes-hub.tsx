"use client";

import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { specialities } from "@/lib/specialities";
import { programs } from "@/lib/catalogue";
import { Catalogue } from "./catalogue";
import { PillTabs } from "./pill-tabs";
import { SpecialitiesBrowser } from "./specialities-browser";

type Tab = "programmes" | "specialities";

/** Programmes with requirements, and the Bolashak priority specialities, on one page. */
export function ProgrammesHub() {
  const params = useSearchParams();
  // Open the specialities while no programme is loaded, so the page is not empty.
  const wanted = params.get("tab") ?? (programs.length ? "programmes" : "specialities");
  const [tab, setTab] = useState<Tab>(wanted === "specialities" ? "specialities" : "programmes");
  return (
    <div>
      <div className="mb-5">
        <PillTabs<Tab>
          label="Programme sections"
          value={tab}
          onChange={setTab}
          tabs={[
            { id: "programmes", label: "Programmes with requirements", count: programs.length },
            { id: "specialities", label: "Bolashak priority specialities", count: specialities.length },
          ]}
        />
      </div>
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === "programmes" ? <Catalogue /> : <SpecialitiesBrowser />}
      </div>
    </div>
  );
}
