import { describe, expect, it } from "vitest";

import type { Course } from "../model/types";

import { searchCourses } from "./search-courses";

const courses = [
  { course_id: 1, course_code: "CS101", course_title: "Programming" },
  { course_id: 2, course_code: "IS201", course_title: "Database Systems" },
] as Course[];

const ids = (term: string) => searchCourses(courses, term).map((course) => course.course_id);

describe("searchCourses", () => {
  it("returns the whole list for a blank term", () => {
    expect(searchCourses(courses, "   ")).toBe(courses);
  });

  it("matches the code or the title regardless of case and padding", () => {
    expect(ids("  cs1 ")).toEqual([1]);
    expect(ids("DATABASE")).toEqual([2]);
  });

  it("returns nothing when no course matches", () => {
    expect(ids("chemistry")).toEqual([]);
  });
});
