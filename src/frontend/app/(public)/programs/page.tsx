import type { Metadata } from "next";
import { Suspense } from "react";
import { ProgrammesHub } from "@/components/programmes-hub";
import { PageIntro, PageLoading } from "@/components/page-intro";

export const metadata: Metadata = { title: "Programmes" };

export default function Programs() {
  return (
    <>
      <PageIntro page="programmes" />
      <Suspense fallback={<PageLoading page="programmes" />}>
        <ProgrammesHub />
      </Suspense>
    </>
  );
}
