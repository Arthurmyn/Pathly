import { pl } from "./types";

/** English: the source dictionary. Russian and Kazakh must have exactly this shape. */
export const en = {
  common: {
    noDate: "no date",
    loading: "Loading…",
    tryAgain: "Try again",
    cancel: "Cancel",
    save: "Save",
    saving: "Saving…",
    open: "Open",
    none: "none",
    back: "Back",
  },
  language: {
    label: "Language",
    choose: "Interface language",
  },
  status: {
    label: { verified: "Verified", unverified: "Unverified", stale: "Stale", missing: "Missing", conflict: "Conflict" },
    help: {
      verified: "Official source, reviewed by an administrator, inside its validity window.",
      unverified: "Entered but not reviewed, or supported only by a secondary or third-party source.",
      stale: "The validity date has passed or the source changed, so we cannot rely on it.",
      missing: "The programme expects this item but no value is stored yet.",
      conflict: "Two sources disagree. It stays unknown until an administrator resolves it.",
    },
    records: pl({ one: "{n} record", other: "{n} records" }),
  },
};
