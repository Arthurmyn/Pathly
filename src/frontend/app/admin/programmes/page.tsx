import type { Metadata } from "next";
import { AdminProgrammes } from "@/components/admin-programmes";

export const metadata: Metadata = { title: "Programmes" };

export default function Page() {
  return <AdminProgrammes />;
}
