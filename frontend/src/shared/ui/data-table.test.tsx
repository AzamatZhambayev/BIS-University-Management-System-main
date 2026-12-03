import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { renderWithClient } from "../../../tests/utils";

import { DataTable, PaginationControls } from "./data-table";

describe("DataTable", () => {
  it("renders an accessible table with a caption, headers and one row per record", () => {
    renderWithClient(
      <DataTable
        caption="Rooms"
        columns={[{ header: "Code", cell: (row: { code: string }) => row.code }]}
        rows={[{ code: "R1" }, { code: "R2" }]}
        rowKey={(row) => row.code}
      />,
    );
    const table = screen.getByRole("table", { name: "Rooms" });
    expect(within(table).getByRole("columnheader", { name: "Code" })).toBeInTheDocument();
    expect(within(table).getAllByRole("cell").map((cell) => cell.textContent)).toEqual(["R1", "R2"]);
  });
});

describe("PaginationControls", () => {
  it("is hidden when everything fits on one page", () => {
    renderWithClient(<PaginationControls page={1} pageCount={1} total={3} onPageChange={() => {}} />);
    expect(screen.queryByRole("navigation")).toBeNull();
  });

  it("disables the edge button and reports the requested page", async () => {
    const onPageChange = vi.fn();
    renderWithClient(<PaginationControls page={1} pageCount={3} total={50} onPageChange={onPageChange} />);
    expect(screen.getByText("Page 1 of 3 · 50 results")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(onPageChange).toHaveBeenCalledWith(2);
  });
});
