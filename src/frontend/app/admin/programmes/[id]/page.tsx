import type { Metadata } from "next";
import { AdminProgramme } from "@/components/admin-programme";

// Programmes come from the API when the page is opened, so the build knows none of them. Cache
// Components needs at least one entry; the placeholder renders "Programme not found".
export function generateStaticParams() {
  return [{ id: "none" }];
}

export const metadata: Metadata = { title: "Programme" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <AdminProgramme id={id} />;
}
