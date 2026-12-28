import type { Metadata } from "next";
import { PrivacyNotice } from "@/components/privacy-notice";

export const metadata: Metadata = { title: "Privacy" };

export default function Privacy() {
  return <PrivacyNotice />;
}
