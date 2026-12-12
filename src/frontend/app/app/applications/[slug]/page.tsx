import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ApplicationView } from "@/components/application-view";
import { getProgram, programs } from "@/lib/catalogue";

export function generateStaticParams() {
  // Cache Components needs at least one entry; while the catalogue is empty the placeholder
  // renders "not found".
  const params = programs.map((p) => ({ slug: p.slug }));
  return params.length ? params : [{ slug: "none" }];
}

export const metadata: Metadata = { title: "Application" };

export default async function Page({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  if (!getProgram(slug)) notFound();
  return <ApplicationView slug={slug} />;
}
