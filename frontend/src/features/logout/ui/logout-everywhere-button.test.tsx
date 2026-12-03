import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { json, renderWithClient, stubLocation } from "../../../../tests/utils";

import { LogoutEverywhereButton } from "./logout-everywhere-button";

async function confirm() {
  await userEvent.click(screen.getByRole("button", { name: "Sign out everywhere" }));
  const dialog = await screen.findByRole("alertdialog");
  await userEvent.click(within(dialog).getByRole("button", { name: "Sign out everywhere" }));
}

describe("LogoutEverywhereButton", () => {
  it("revokes every session after confirmation and returns to login", async () => {
    const assign = stubLocation("/profile");
    const fetchMock = vi.fn(async () => json({ message: "ok" }));
    vi.stubGlobal("fetch", fetchMock);
    renderWithClient(<LogoutEverywhereButton />);
    await confirm();
    await waitFor(() => expect(assign).toHaveBeenCalledWith("/login"));
    expect(fetchMock).toHaveBeenCalledWith("/api/auth/logout?scope=all", { method: "POST" });
  });

  it("stays open and explains a failure", async () => {
    const assign = stubLocation("/profile");
    vi.stubGlobal("fetch", async () => json({}, 500));
    renderWithClient(<LogoutEverywhereButton />);
    await confirm();
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not reach the server");
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(assign).not.toHaveBeenCalled();
  });
});
