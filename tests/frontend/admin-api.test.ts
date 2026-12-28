import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { adminErrorText, allPages, nextStatuses, slugOf, parseValue, queueReason, statusChangeProblem, valueText, type QueueItem, type RecordStatus } from "@/lib/admin-api";
import { ApiError, NETWORK_ERROR } from "@/lib/api/client";

const BACKEND = path.resolve(__dirname, "../../src/backend/app/domain/verification.py");

describe("nextStatuses", () => {
  it("matches the backend's ALLOWED_TRANSITIONS", () => {
    const source = readFileSync(BACKEND, "utf-8");
    const letters: Record<string, RecordStatus> = { V: "verified", U: "unverified", S: "stale", M: "missing", C: "conflict" };
    const table = source.slice(source.indexOf("ALLOWED_TRANSITIONS"));
    let rows = 0;
    for (const [, from, to] of table.matchAll(/^\s+([VUSMC]): frozenset\(\{([VUSMC, ]+)\}\)/gm)) {
      const expected = to.split(",").map((x) => letters[x.trim()]).sort();
      expect([...nextStatuses(letters[from])].sort()).toEqual(expected);
      rows++;
    }
    expect(rows).toBe(5);
  });
});

describe("statusChangeProblem", () => {
  const blank = { note: "", value: "" };

  it("asks for a Tier 1 source and a value before Verified", () => {
    expect(statusChangeProblem("verified", { value: 7, tier: 2 }, blank)).toMatch(/Tier 1/);
    expect(statusChangeProblem("verified", { value: null, tier: 1 }, blank)).toMatch(/value/);
    expect(statusChangeProblem("verified", { value: 7, tier: 1 }, blank)).toBeNull();
  });

  it("asks for a note before Conflict and a value before leaving Missing", () => {
    expect(statusChangeProblem("conflict", { value: 7, tier: 1 }, blank)).toMatch(/note/);
    expect(statusChangeProblem("conflict", { value: 7, tier: 1 }, { note: "Page and PDF differ", value: "" })).toBeNull();
    expect(statusChangeProblem("unverified", { value: null, tier: 1 }, blank)).toMatch(/value/);
    expect(statusChangeProblem("unverified", { value: null, tier: 1 }, { note: "", value: "7" })).toBeNull();
  });
});

describe("parseValue", () => {
  it("reads numbers, lists and booleans by operator", () => {
    expect(parseValue("gte", " 7.0 ")).toBe(7);
    expect(parseValue("in", "bachelor, master")).toEqual(["bachelor", "master"]);
    expect(parseValue("eq", "true")).toBe(true);
    expect(parseValue("eq", "GRE")).toBe("GRE");
    expect(parseValue("gte", "")).toBeNull();
  });

  it("round-trips through valueText", () => {
    expect(valueText(["bachelor", "master"])).toBe("bachelor, master");
    expect(parseValue("in", valueText(["bachelor", "master"]))).toEqual(["bachelor", "master"]);
    expect(valueText(null)).toBe("");
  });
});

describe("queueReason", () => {
  const item = (over: Partial<QueueItem>) =>
    ({ status: "missing", stored_status: "missing", conflict_note: null, valid_until: null, source_changed: false, source: { id: 1, url: "https://x", title: "x", tier: 1 }, ...over }) as QueueItem;

  it("explains each queue", () => {
    expect(queueReason(item({ status: "conflict", conflict_note: "PDF says 7.0" }))).toBe("PDF says 7.0");
    expect(queueReason(item({ status: "stale", valid_until: "2026-06-30" }))).toMatch(/30 Jun 2026/);
    expect(queueReason(item({ status: "unverified", source: { id: 1, url: "https://x", title: "x", tier: 3 } }))).toMatch(/Tier 3/);
    expect(queueReason(item({ status: "unverified", stored_status: "verified" }))).toMatch(/no longer counts/);
  });

  it("says when the source page changed", () => {
    expect(queueReason(item({ source_changed: true }))).toMatch(/source page changed/);
  });
});

describe("adminErrorText", () => {
  it("shows the backend's reason for a refused status change", () => {
    expect(adminErrorText(new ApiError(409, "conflict", "Only a Tier 1 source can make a record Verified"), "change the status")).toBe("Not changed: Only a Tier 1 source can make a record Verified");
  });

  it("lists validation errors", () => {
    const detail = [{ loc: ["body", "value"], msg: "Value error, value must be a number for gte and lte" }];
    expect(adminErrorText(new ApiError(422, "validation_error", "x", null, null, detail), "save")).toBe("Please correct: value: value must be a number for gte and lte");
  });

  it("covers sessions, roles and the network", () => {
    expect(adminErrorText(new ApiError(401, "unauthorized", "x"), "save")).toMatch(/Log in again/);
    expect(adminErrorText(new ApiError(403, "forbidden", "x"), "save")).toMatch(/Only administrators/);
    expect(adminErrorText(new ApiError(0, NETWORK_ERROR, "x"), "save")).toMatch(/Cannot reach Pathly/);
  });
});

describe("allPages", () => {
  it("reads until a page is not full", async () => {
    const offsets: number[] = [];
    const all = await allPages(async (limit, offset) => {
      offsets.push(offset);
      return offset === 0 ? [1, 2] : [3];
    }, 2);
    expect(all).toEqual([1, 2, 3]);
    expect(offsets).toEqual([0, 2]);
  });
});

describe("slugOf", () => {
  it("makes a slug the API accepts", () => {
    expect(slugOf("MSc Data Science (Part-time)")).toBe("msc-data-science-part-time");
    expect(slugOf("  Ångström  Lab ")).toBe("angstrom-lab");
    expect(slugOf("a".repeat(130) + " b")).toMatch(/^a{120}$/);
    expect(slugOf("---")).toBe("");
  });
});
