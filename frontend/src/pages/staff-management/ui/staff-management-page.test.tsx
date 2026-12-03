import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { User } from "@/entities/user";

import { renderWithClient, stubApi } from "../../../../tests/utils";

import { StaffManagementPage } from "./staff-management-page";

const staff: User[] = [
  { id: 1, email: "admin@example.edu", role: "ADMIN", is_active: true, full_name: "Ada Admin" },
  { id: 2, email: "teacher@example.edu", role: "TEACHER", is_active: true, full_name: "Tom Teacher" },
  { id: 3, email: "student@example.edu", role: "STUDENT", is_active: true },
];

describe("StaffManagementPage", () => {
  it("lists staff with readable role names and leaves students out", async () => {
    stubApi({ "GET /api/proxy/users": staff });
    const { container } = renderWithClient(<StaffManagementPage />, staff[0]);
    const teacherRow = (await screen.findByText("teacher@example.edu")).closest("tr")!;
    expect(within(teacherRow).getByText("Teacher")).toBeInTheDocument();
    const adminRow = screen.getByText("admin@example.edu").closest("tr")!;
    expect(within(adminRow).getByText("Administrator")).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/pages\.staffManagement\.role/);
    expect(screen.queryByText("student@example.edu")).toBeNull();
  });

  it("lets the action buttons wrap instead of overflowing a narrow screen", async () => {
    stubApi({ "GET /api/proxy/users": staff });
    renderWithClient(<StaffManagementPage />, staff[0]);
    const button = await screen.findAllByRole("button", { name: "Change password" });
    expect(button[0].parentElement).toHaveClass("flex-wrap");
  });
});
