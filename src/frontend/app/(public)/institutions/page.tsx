import type { Metadata } from "next";
import { InstitutionsBrowser } from "@/components/institutions-browser";
import { PageIntro } from "@/components/page-intro";

export const metadata: Metadata = { title: "Institutions" };

export default function Institutions() {
  return (
    <>
      <PageIntro page="institutions" />
      <InstitutionsBrowser />
    </>
  );
}
