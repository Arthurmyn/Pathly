import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { RequirementEditor } from "@/components/requirement-editor";
import { getRequirement, requirements } from "@/lib/catalogue";

export function generateStaticParams() {
  // Cache Components needs at least one entry; while the catalogue is empty the placeholder
  // renders "not found".
  const params = requirements.map((r) => ({ id: r.id }));
  return params.length ? params : [{ id: "none" }];
}

export const metadata: Metadata = { title: "Requirement" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!getRequirement(id)) notFound();
  return <RequirementEditor id={id} />;
}
