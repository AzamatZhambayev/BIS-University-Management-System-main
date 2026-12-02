import { describe, expect, it } from "vitest";

import { formatTime, toMeetingDay, toMinutes, WEEKDAYS } from "./time";

describe("campus time helpers", () => {
  it("converts HH:MM and HH:MM:SS to minutes after midnight", () => {
    expect(toMinutes("00:00")).toBe(0);
    expect(toMinutes("10:30:00")).toBe(630);
    expect(toMinutes("23:59")).toBe(1439);
  });

  it("drops seconds so the value fits a time input", () => {
    expect(formatTime("09:05:00")).toBe("09:05");
    expect(formatTime("09:05")).toBe("09:05");
  });

  it("maps the JavaScript week (Sunday first) onto the backend week (Monday first)", () => {
    // 2026-11-30 is a Monday, 2026-12-06 a Sunday.
    expect(toMeetingDay(new Date(2026, 10, 30))).toBe(0);
    expect(toMeetingDay(new Date(2026, 11, 6))).toBe(6);
    expect(WEEKDAYS[toMeetingDay(new Date(2026, 11, 1))]).toBe("Tuesday");
  });
});
