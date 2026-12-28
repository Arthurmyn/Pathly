import type { Metadata } from "next";
import { HowItWorksPage } from "@/components/how-it-works";

export const metadata: Metadata = { title: "How it works" };

export default function HowItWorks() {
  return <HowItWorksPage />;
}
