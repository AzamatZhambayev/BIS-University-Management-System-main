import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { User } from "@/entities/user";

import { renderWithClient } from "../../../../tests/utils";

import { ProfilePage } from "./profile-page";

const account = (role: User["role"]): User => ({ id: 7, email: "staff@example.edu", role, is_active: true });

describe("ProfilePage", () => {
  it.each([
    ["ADMIN", "Administrator"],
    ["TEACHER", "Teacher"],
  ] as const)("shows the %s role by its name, not as a translation key", (role, label) => {
    const { container } = renderWithClient(<ProfilePage />, account(role));
    expect(screen.getByText(label)).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/pages\.profile\.role/);
  });
});
