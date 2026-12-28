"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError } from "./api/client";
import { fetchProgramme, fetchProgrammes, type CatalogueEntry, type CatalogueProgramme, type ServerFilters } from "./catalogue-api";

export type Loaded<T> = { status: "loading" } | { status: "error"; error: ApiError } | { status: "ready"; data: T };

function asApiError(error: unknown): ApiError {
  return error instanceof ApiError ? error : new ApiError(0, "unexpected_error", "Something went wrong while loading this page.");
}

/**
 * Runs `load` when `key` changes and again when `reload` is called; a newer run cancels the older one.
 * An answer belongs to the run that asked for it, so while a new run is under way the state is "loading".
 */
export function useLoad<T>(key: string, load: (signal: AbortSignal) => Promise<T>): [Loaded<T>, () => void] {
  const [attempt, setAttempt] = useState(0);
  const token = `${key}#${attempt}`;
  const [answer, setAnswer] = useState<{ token: string; value: Loaded<T> } | null>(null);
  const latest = useRef(load);
  useEffect(() => {
    latest.current = load;
  });
  useEffect(() => {
    const controller = new AbortController();
    latest.current(controller.signal).then(
      (data) => !controller.signal.aborted && setAnswer({ token, value: { status: "ready", data } }),
      (error) => !controller.signal.aborted && setAnswer({ token, value: { status: "error", error: asApiError(error) } }),
    );
    return () => controller.abort();
  }, [token]);
  return [answer?.token === token ? answer.value : { status: "loading" }, () => setAttempt((n) => n + 1)];
}

/** Programmes that match the filters the API supports (level, country, field). */
export function useProgrammes(filters: ServerFilters): [Loaded<CatalogueEntry[]>, () => void] {
  const key = JSON.stringify([filters.level ?? [], filters.country ?? [], filters.field ?? []]);
  return useLoad(key, (signal) => fetchProgrammes(filters, undefined, signal));
}

/** One programme by slug; `data` is null when no programme has it. */
export function useProgramme(slug: string): [Loaded<CatalogueProgramme | null>, () => void] {
  return useLoad(slug, (signal) => fetchProgramme(slug, undefined, signal));
}

let everything: Promise<CatalogueEntry[]> | null = null;

/**
 * Every programme the API has, kept for the pages that only need names, countries and counts. The answer
 * is shared between components; `reload` asks the API again. Nothing comes from a data file.
 */
export function useAllProgrammes(): [Loaded<CatalogueEntry[]>, () => void] {
  const [loaded, reload] = useLoad("all-programmes", () => {
    everything ??= fetchProgrammes({}).catch((error) => {
      everything = null;
      throw error;
    });
    return everything;
  });
  return [
    loaded,
    () => {
      everything = null;
      reload();
    },
  ];
}
