import { describe, expect, it } from "vitest";
import { advisorFailureText, answerParts, isDataGap, loadProgrammeIds, verificationTargets, type AdvisorReply, type AdvisorSource } from "@/lib/advisor";
import { ApiError, NETWORK_ERROR, type Client } from "@/lib/api/client";
import type { Requirement } from "@/lib/types";

const source = (chunk_id: number): AdvisorSource => ({
  chunk_id,
  text: `Passage ${chunk_id}`,
  kind: "requirement",
  record_kind: "language_min",
  programme_id: 6,
  source_url: "https://cs.nyu.edu/home/master/prospective_faq.html",
  source_title: "NYU MS FAQ",
  source_tier: 1,
  verified_at: "2026-12-26",
  valid_until: "2027-06-24",
});

const reply = (over: Partial<AdvisorReply>): AdvisorReply => ({
  status: "answered",
  answer: "",
  sources: [],
  scope: { programme_id: 6, programme_name: "MS Computer Science", requirement_types: [], widened: false },
  notices: [],
  official_url: "https://cs.nyu.edu",
  call_id: null,
  conversation_id: 1,
  question_id: 1,
  answer_id: 2,
  ...over,
});

const req = (id: string, kind: Requirement["kind"], status: Requirement["status"]): Requirement => ({
  id,
  programSlug: "nyu-ms-cs",
  kind,
  label: id,
  value: null,
  pathway: "default",
  source: null,
  status,
  verifiedAt: null,
  validUntil: null,
});

describe("answerParts", () => {
  it("numbers citations in the order of sources and keeps the text around them", () => {
    const parts = answerParts({ answer: "TOEFL 100 [C9]. IELTS 7.0 [C4].", sources: [source(4), source(9)] });
    expect(parts.map((p) => ("cite" in p ? p.cite : p.text))).toEqual(["TOEFL 100 ", 2, ". IELTS 7.0 ", 1, "."]);
  });

  it("drops a mark of a passage that is not among the sources", () => {
    const parts = answerParts({ answer: "A [C1] B [C77]", sources: [source(1)] });
    expect(parts.map((p) => ("cite" in p ? p.cite : p.text))).toEqual(["A ", 1, " B "]);
  });

  it("returns a refusal text as one piece", () => {
    expect(answerParts({ answer: "No verified source.", sources: [] })).toEqual([{ text: "No verified source." }]);
  });
});

describe("verificationTargets", () => {
  const reqs = [req("toefl", "language_min", "verified"), req("ielts", "language_min", "stale"), req("gpa", "gpa_min", "missing")];

  it("offers the asked kinds, records that are not Verified first", () => {
    const r = reply({ status: "no_verified_sources", scope: { requirement_types: ["language_min"], widened: false } });
    expect(verificationTargets(r, reqs)).toEqual(["ielts"]);
  });

  it("prefers the kinds of Stale or Conflict notices", () => {
    const r = reply({
      status: "record_stale",
      scope: { requirement_types: ["language_min", "gpa_min"], widened: false },
      notices: [{ kind: "requirement", record_kind: "gpa_min", label: "GPA", status: "stale", source_url: "u", source_title: "t" }],
    });
    expect(verificationTargets(r, reqs)).toEqual(["gpa"]);
  });

  it("falls back to Verified records of the kind when nothing else matches", () => {
    const r = reply({ status: "not_answerable", scope: { requirement_types: ["language_min"], widened: false } });
    expect(verificationTargets(r, [req("toefl", "language_min", "verified")])).toEqual(["toefl"]);
  });

  it("offers nothing for an answer, an off-topic question or an answer that failed its checks", () => {
    for (const status of ["answered", "off_topic", "invalid_citation"] as const) {
      expect(verificationTargets(reply({ status, scope: { requirement_types: ["language_min"], widened: false } }), reqs)).toEqual([]);
      expect(isDataGap(status)).toBe(false);
    }
  });
});

describe("advisorFailureText", () => {
  it("explains a failed model call without blaming the applicant", () => {
    expect(advisorFailureText(new ApiError(503, "unavailable", "x"))).toMatch(/not available right now/);
    expect(advisorFailureText(new ApiError(502, "invalid_output", "x"))).toMatch(/not available right now/);
  });

  it("gives the wait of a rate limit", () => {
    expect(advisorFailureText(new ApiError(429, "rate_limited", "x", null, 30))).toMatch(/30 seconds/);
  });

  it("covers an unknown programme, an ended session and no network", () => {
    expect(advisorFailureText(new ApiError(404, "not_found", "x"))).toMatch(/not in the Pathly catalogue/);
    expect(advisorFailureText(new ApiError(401, "unauthorized", "x"))).toMatch(/Log in again/);
    expect(advisorFailureText(new ApiError(0, NETWORK_ERROR, "x"))).toMatch(/Cannot reach Pathly/);
  });
});

describe("loadProgrammeIds", () => {
  it("reads every page of the catalogue", async () => {
    const calls: unknown[] = [];
    const client = {
      async request(_m: string, _p: string, options: { query: { offset: number } }) {
        calls.push(options.query.offset);
        const items = options.query.offset === 0 ? [{ slug: "a", id: 1 }] : [{ slug: "b", id: 2 }];
        return { total: 201, limit: 200, offset: options.query.offset, items };
      },
    } as unknown as Client;
    const ids = await loadProgrammeIds(client);
    expect([...ids]).toEqual([["a", 1], ["b", 2]]);
    expect(calls).toEqual([0, 200]);
  });
});
