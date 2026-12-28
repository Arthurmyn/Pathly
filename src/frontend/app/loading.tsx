import { LoadingText } from "@/components/system-pages";

/** Shown while a page streams in. Announced to screen readers, and quiet for reduced motion. */
export default function Loading() {
  return (
    <div className="px-5 py-8 md:px-8" role="status" aria-live="polite" aria-busy="true">
      <LoadingText />
    </div>
  );
}
