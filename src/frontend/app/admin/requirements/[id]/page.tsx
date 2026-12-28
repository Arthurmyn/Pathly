import type { Metadata } from "next";
import { RequirementEditor } from "@/components/requirement-editor";

// Requirements come from the API when the page is opened, so the build knows none of them. Cache
// Components needs at least one entry; the placeholder renders "Requirement not found".
export function generateStaticParams() {
  return [{ id: "none" }];
}

export const metadata: Metadata = { title: "Requirement" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <RequirementEditor id={id} />;
}
