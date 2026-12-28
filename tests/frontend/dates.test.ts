import { describe, expect, it } from "vitest";
import { todayIso } from "@/lib/dates";

describe("todayIso", () => {
  it("is the date of the clock it is given, in the visitor's time zone", () => {
    expect(todayIso(new Date(2027, 0, 5, 23, 59))).toBe("2027-01-05");
    expect(todayIso(new Date(2026, 11, 31, 0, 1))).toBe("2026-12-31");
  });

  it("is today's date when no clock is given", () => {
    expect(todayIso()).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(todayIso()).toBe(todayIso(new Date()));
  });
});
