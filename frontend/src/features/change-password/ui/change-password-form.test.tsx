import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { apiError, json, renderWithClient } from "../../../../tests/utils";

import { ChangePasswordForm } from "./change-password-form";

const CURRENT = "old-test-password";
const NEXT = "new-test-password-123";

async function fill(current: string, next: string, confirm = next) {
  if (current) await userEvent.type(screen.getByLabelText("Current password"), current);
  await userEvent.type(screen.getByLabelText("New password"), next);
  await userEvent.type(screen.getByLabelText("Repeat new password"), confirm);
  await userEvent.click(screen.getByRole("button", { name: "Change password" }));
}

describe("ChangePasswordForm", () => {
  it("rejects a short new password without calling the server", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    renderWithClient(<ChangePasswordForm />);
    await fill(CURRENT, "short");
    expect(await screen.findByText("Use at least 12 characters.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("requires the current password and a matching repeat", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    renderWithClient(<ChangePasswordForm />);
    await fill("", NEXT, `${NEXT}x`);
    expect(await screen.findByText("Enter your current password.")).toBeInTheDocument();
    expect(screen.getByText("Passwords do not match.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("sends only the two passwords and clears the form on success", async () => {
    const fetchMock = vi.fn(async (..._args: [string, RequestInit]) => json({ message: "ok" }));
    vi.stubGlobal("fetch", fetchMock);
    renderWithClient(<ChangePasswordForm />);
    await fill(CURRENT, NEXT);
    await waitFor(() => expect(screen.getByLabelText("New password")).toHaveValue(""));
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/proxy/auth/password");
    expect(JSON.parse(String(init.body))).toEqual({ current_password: CURRENT, new_password: NEXT });
  });

  it("puts a wrong current password on its own field", async () => {
    vi.stubGlobal("fetch", async () => apiError(400, "INVALID_CURRENT_PASSWORD"));
    renderWithClient(<ChangePasswordForm />);
    await fill(CURRENT, NEXT);
    expect(await screen.findByText("Current password is incorrect.")).toBeInTheDocument();
    expect(screen.getByLabelText("Current password")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getAllByRole("alert")).toHaveLength(1);
  });

  it("can reveal and hide the typed passwords", async () => {
    renderWithClient(<ChangePasswordForm />);
    const field = screen.getByLabelText("New password");
    expect(field).toHaveAttribute("type", "password");
    await userEvent.click(screen.getByRole("checkbox", { name: "Show passwords" }));
    expect(field).toHaveAttribute("type", "text");
    await userEvent.click(screen.getByRole("checkbox", { name: "Show passwords" }));
    expect(field).toHaveAttribute("type", "password");
  });
});
