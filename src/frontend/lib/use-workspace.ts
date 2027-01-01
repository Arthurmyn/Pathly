"use client";

import { useAuth } from "./auth/store";
import { loadWorkspace, type WorkspaceCard } from "./workspace";
import { useLoad, type Loaded } from "./use-catalogue";

/** The signed-in applicant's applications with their reports and plans, or nothing when `enabled` is false. */
export function useWorkspace(enabled: boolean): [Loaded<WorkspaceCard[]>, () => void] {
  const token = useAuth().session?.token ?? "";
  const on = enabled && token !== "";
  return useLoad(on ? token : "off", (signal) => (on ? loadWorkspace(token, undefined, signal) : Promise.resolve([])));
}
