import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { Course } from "@/entities/course";

import { apiError, json, renderWithClient } from "../../../../tests/utils";

import { DeleteCourseButton } from "./delete-course-button";

const course = { course_id: 9, course_code: "CS101" } as Course;

async function confirm() {
  await userEvent.click(screen.getByRole("button", { name: "Delete" }));
  await userEvent.click(await screen.findByRole("button", { name: "Delete course" }));
}

describe("DeleteCourseButton", () => {
  it("deletes the course and closes the dialog", async () => {
    const fetchMock = vi.fn(async (..._args: [string, RequestInit]) => json({ message: "ok" }));
    vi.stubGlobal("fetch", fetchMock);
    renderWithClient(<DeleteCourseButton course={course} />);
    await confirm();
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(fetchMock.mock.calls[0][0]).toBe("/api/proxy/courses/9");
    expect(fetchMock.mock.calls[0][1].method).toBe("DELETE");
  });

  it("keeps the dialog open when sections still use the course", async () => {
    vi.stubGlobal("fetch", async () => apiError(409, "INTEGRITY_CONFLICT"));
    renderWithClient(<DeleteCourseButton course={course} />);
    await confirm();
    expect(await screen.findByRole("alert")).toHaveTextContent("This course still has sections");
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
  });
});
