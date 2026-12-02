import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { renderWithClient, stubApi } from "../../../../tests/utils";

import { GradeSheet } from "./grade-sheet";

const row = {
  registration_id: 5,
  student_number: "26ID000005",
  full_name: "Alex Morgan",
  attestation_1: 10,
  attestation_2: 10,
  final_exam: null,
  total: 20,
  letter: null,
};
const sheet = (editable = true) => ({ rows: [row], closed: !editable, editable });
const PATH = "/api/proxy/sections/3/grades";

const mark = (field: string) => screen.findByRole("spinbutton", { name: `${field} for Alex Morgan` });
const save = () => userEvent.click(screen.getByRole("button", { name: "Save grades" }));
const patches = (fetchMock: ReturnType<typeof stubApi>) => fetchMock.mock.calls.filter(([, init]) => init?.method === "PATCH");

describe("GradeSheet", () => {
  it("opens the final exam only after 30 attestation points", async () => {
    stubApi({ [`GET ${PATH}`]: sheet() });
    renderWithClient(<GradeSheet sectionId={3} />);
    expect(await screen.findByText("Not admitted")).toBeInTheDocument();
    const second = await mark("Attestation 2");
    await userEvent.clear(second);
    await userEvent.type(second, "20");
    expect(screen.queryByText("Not admitted")).toBeNull();
    expect(await mark("Final exam")).toBeEnabled();
  });

  it("refuses an out-of-range mark before sending anything", async () => {
    const fetchMock = stubApi({ [`GET ${PATH}`]: sheet() });
    renderWithClient(<GradeSheet sectionId={3} />);
    const first = await mark("Attestation 1");
    await userEvent.clear(first);
    await userEvent.type(first, "31");
    await save();
    // The input's own min/max constraint stops the submit.
    expect(first).toBeInvalid();
    expect(patches(fetchMock)).toHaveLength(0);
  });

  it("sends the edited row as numbers", async () => {
    const fetchMock = stubApi({ [`GET ${PATH}`]: sheet(), [`PATCH ${PATH}`]: sheet() });
    renderWithClient(<GradeSheet sectionId={3} />);
    const first = await mark("Attestation 1");
    await userEvent.clear(first);
    await userEvent.type(first, "25.5");
    await save();
    await waitFor(() => expect(patches(fetchMock)).toHaveLength(1));
    expect(JSON.parse(String(patches(fetchMock)[0][1]!.body))).toEqual([
      { registration_id: 5, attestation_1: 25.5, attestation_2: 10, final_exam: null },
    ]);
  });

  it("locks the sheet after the semester has ended", async () => {
    stubApi({ [`GET ${PATH}`]: sheet(false) });
    renderWithClient(<GradeSheet sectionId={3} />);
    expect(await mark("Attestation 1")).toBeDisabled();
    expect(screen.getByText(/grades are locked/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save grades" })).toBeNull();
  });
});
