import { describe, expect, it } from "vitest";

import en from "../messages/en.json";
import kk from "../messages/kk.json";
import ru from "../messages/ru.json";

const LOCALES = { en, ru, kk } as const;

function flatten(value: unknown, prefix = ""): Record<string, string> {
  if (typeof value === "string") return { [prefix]: value };
  return Object.entries(value as Record<string, unknown>).reduce((all, [key, child]) => ({ ...all, ...flatten(child, prefix ? `${prefix}.${key}` : key) }), {});
}

const flat = Object.fromEntries(Object.entries(LOCALES).map(([locale, messages]) => [locale, flatten(messages)]));

describe("translations", () => {
  it.each(["ru", "kk"])("%s has exactly the same keys as English", (locale) => {
    const english = Object.keys(flat.en);
    const other = Object.keys(flat[locale]);
    expect(english.filter((key) => !other.includes(key))).toEqual([]);
    expect(other.filter((key) => !english.includes(key))).toEqual([]);
  });

  it.each(Object.keys(LOCALES))("%s has no empty text", (locale) => {
    expect(Object.entries(flat[locale]).filter(([, text]) => !text.trim())).toEqual([]);
  });

  it.each(Object.keys(LOCALES))("%s names every user role and enrollment error the interface shows", (locale) => {
    for (const key of ["entities.user.role.student", "entities.user.role.teacher", "entities.user.role.admin", "errors.CANCELLATION_CLOSED", "errors.GRADING_CLOSED", "errors.SCHEDULE_CONFLICT"]) {
      expect(flat[locale][key], `${locale}: ${key}`).toBeTruthy();
    }
  });
});
