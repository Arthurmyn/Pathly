import type { Metadata } from "next";
import { ProgramView } from "@/components/program-view";

// The programmes come from the API when the page is opened, so the build knows none of them. Cache
// Components needs at least one entry; the placeholder renders "Programme not found".
export function generateStaticParams() {
  return [{ slug: "none" }];
}

export const metadata: Metadata = { title: "Programme" };

export default async function ProgramPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return <ProgramView slug={slug} />;
}
