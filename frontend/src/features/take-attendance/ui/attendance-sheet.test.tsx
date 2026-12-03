import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { renderWithClient, stubApi } from "../../../../tests/utils";

import { AttendanceSheet } from "./attendance-sheet";

// An object (not an array), so stubApi returns it as is.
const sheet = {
  rows: [
    { registration_id: 1, student_number: "26ID000001", full_name: "Alex Morgan", status: "ABSENT" },
    { registration_id: 2, student_number: "26ID000002", full_name: "Sam Rivera", status: null },
  ],
};
const PATH = "/api/proxy/attendance/classes/7";

const renderSheet = (editable = true) => renderWithClient(<AttendanceSheet meetingId={7} date="2026-11-30" editable={editable} />);
const radio = async (student: string, name: string) =>
  within(await screen.findByRole("radiogroup", { name: `Attendance of ${student}` })).getByRole("radio", { name });

describe("AttendanceSheet", () => {
  it("shows saved marks and progress, with nothing to save yet", async () => {
    stubApi({ [`GET ${PATH}`]: sheet });
    renderSheet();
    expect(await radio("Alex Morgan", "Absent")).toBeChecked();
    expect(screen.getByText("Marked 1 of 2")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save attendance" })).toBeDisabled();
  });

  it("marks only the remaining students present and saves just the changes", async () => {
    const fetchMock = stubApi({ [`GET ${PATH}`]: sheet, [`PATCH ${PATH}`]: sheet });
    renderSheet();
    await userEvent.click(await screen.findByRole("button", { name: "Mark the rest present" }));
    expect(await radio("Sam Rivera", "Present")).toBeChecked();
    expect(await radio("Alex Morgan", "Absent")).toBeChecked();
    await userEvent.click(screen.getByRole("button", { name: "Save attendance" }));
    await waitFor(() => expect(fetchMock.mock.calls.some(([, init]) => init?.method === "PATCH")).toBe(true));
    const [url, init] = fetchMock.mock.calls.find(([, options]) => options?.method === "PATCH")!;
    expect(String(url)).toBe(`${PATH}?date=2026-11-30`);
    expect(JSON.parse(String(init!.body))).toEqual([{ registration_id: 2, status: "PRESENT" }]);
  });

  it("is read-only when attendance cannot be edited", async () => {
    stubApi({ [`GET ${PATH}`]: sheet });
    renderSheet(false);
    expect(await radio("Sam Rivera", "Late")).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Save attendance" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Mark the rest present" })).toBeNull();
  });
});
