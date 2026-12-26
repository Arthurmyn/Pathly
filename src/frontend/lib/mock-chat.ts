import { describeRequired } from "./eligibility";
import { formatDate } from "./dates";
import { effectiveStatus } from "./status";
import type { Requirement } from "./types";

export interface AdvisorReply {
  text: string;
  /** Present when the answer comes from a Verified record. */
  source?: { label: string; quote: string; host: string; tier: number; verifiedAt: string };
  /** True when the advisor refuses because there is no verified source. */
  refusal?: boolean;
  requirementId?: string;
}

const TOPICS: { re: RegExp; kinds: Requirement["kind"][]; test?: string }[] = [
  { re: /toefl/, kinds: ["language_min"], test: "toefl" },
  { re: /ielts/, kinds: ["language_min"], test: "ielts" },
  { re: /english|language|язык|англий/, kinds: ["language_min"] },
  { re: /gpa|grade|балл|оценк/, kinds: ["gpa_min"] },
  { re: /exam|test|gre|sat|ent|экзамен/, kinds: ["exam_required"] },
  { re: /work|experience|опыт/, kinds: ["work_experience_min"] },
  { re: /document|документ/, kinds: ["documents_ready"] },
  { re: /degree|diploma|bachelor|master|диплом/, kinds: ["degree_required"] },
];

/** Mock advisor: answers only from the programme's requirements, and only when the record is Verified. */
export function mockAdvisorReply(question: string, reqs: Requirement[], programName: string, today: string): AdvisorReply {
  const q = question.toLowerCase();

  if (/deadline|дедлайн|срок|when/.test(q) && !/work/.test(q)) {
    return { text: "Deadlines are shown on the programme page with their own source and date. Open the programme to see the verified deadline, or the roadmap to see dated tasks." };
  }
  if (/chance|probab|will i (get|be accepted)|шанс|поступлю/.test(q)) {
    return { refusal: true, text: "I do not estimate a chance of admission. I can tell you which requirements you meet, which you do not, and which cannot be confirmed yet." };
  }

  const topic = TOPICS.find((t) => t.re.test(q));
  if (!topic) {
    return { text: `I can answer questions about the requirements of ${programName}: language tests, GPA, exams, work experience, documents and accepted degrees. Try “What TOEFL score do I need?”.` };
  }
  const candidates = reqs.filter((r) => topic.kinds.includes(r.kind) && (!topic.test || r.test === topic.test));
  if (candidates.length === 0) {
    return { refusal: true, text: `${programName} has no ${topic.test ? topic.test.toUpperCase() + " " : ""}requirement stored for this topic, so I will not guess.` };
  }
  const verified = candidates.find((r) => effectiveStatus(r, today) === "verified" && r.source);
  if (!verified) {
    const r = candidates[0];
    const st = effectiveStatus(r, today);
    const reason: { [k: string]: string } = {
      missing: "No value is stored for this requirement yet.",
      unverified: "The stored value has not been verified against an official source.",
      stale: `The source expired on ${formatDate(r.validUntil)}.`,
      conflict: r.conflictNote ?? "Two sources disagree.",
    };
    return { refusal: true, requirementId: r.id, text: `I can't answer this from verified sources. ${reason[st] ?? ""} I won't guess; you can ask an administrator to re-verify it.` };
  }
  return {
    text: `${programName}: ${describeRequired(verified)}.`,
    requirementId: verified.id,
    source: {
      label: verified.label,
      quote: describeRequired(verified),
      host: verified.source!.url.replace(/^https?:\/\//, "").split("/")[0],
      tier: verified.source!.tier,
      verifiedAt: verified.verifiedAt ?? "",
    },
  };
}
