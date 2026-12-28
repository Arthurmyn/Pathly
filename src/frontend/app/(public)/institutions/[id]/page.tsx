import type { Metadata } from "next";
import { InstitutionView } from "@/components/institution-view";

// The universities come from the API when the page is opened, so the build knows none of them. Cache
// Components needs at least one entry; the placeholder renders "not found".
export function generateStaticParams() {
  return [{ id: "none" }];
}

export const metadata: Metadata = { title: "Institution" };

export default async function InstitutionPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <InstitutionView id={id} />;
}
