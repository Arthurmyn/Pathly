import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacy" };

export default function Privacy() {
  return (
    <article className="mx-auto max-w-3xl space-y-6">
      <h1 className="text-3xl font-semibold tracking-tight">Privacy</h1>
      <p className="text-muted">This page describes the intended behaviour of the platform. What the demo already does is under &quot;In this demo&quot; below.</p>
      <section className="space-y-2">
        <h2 className="text-xl font-semibold">What is stored</h2>
        <p className="text-muted">Only the profile fields needed to compare you with requirements: degree, field, target level and country, GPA, language score, exams, work experience, intake and budget. No documents are uploaded.</p>
      </section>
      <section className="space-y-2">
        <h2 className="text-xl font-semibold">What is sent to the AI provider</h2>
        <p className="text-muted">Only the text of your message needed to extract the profile or answer a question, and the verified records that support an answer. Eligibility is never decided by the language model.</p>
      </section>
      <section className="space-y-2">
        <h2 className="text-xl font-semibold">Delete your data</h2>
        <p className="text-muted">You can delete your account and all of your data in Settings. This removes your profile and chat history.</p>
      </section>
      <section className="space-y-2">
        <h2 className="text-xl font-semibold">In this demo</h2>
        <p className="text-muted">
          Your account and your profile are stored on the Pathly server. The AI onboarding does not store your messages; it keeps the values it proposed, the values it could not use
          and a record of each call to the language model (time, model, outcome and which fields it found). The advisor keeps your questions, with e-mail addresses, phone and
          identity numbers and introduced names removed, and its answers as chat history on the server. Your shortlist, roadmap progress and settings, and the profile fields the
          server does not take (educational programme, speciality, work role and exam scores), live only in this browser (local storage). Deleting the account on the server is not
          connected to the Settings page yet.
        </p>
      </section>
    </article>
  );
}
