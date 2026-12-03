import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderWithClient } from "../../../../tests/utils";

import { RegistrationStatusBadge } from "./status-badge";

describe("RegistrationStatusBadge", () => {
  it("labels every known status with text and a decorative icon", () => {
    for (const status of ["Enrolled", "Pending", "Rejected", "Cancelled"]) {
      const { container, unmount } = renderWithClient(<RegistrationStatusBadge status={status} />);
      expect(screen.getByText(status)).toBeInTheDocument();
      expect(container.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
      unmount();
    }
  });

  it("shows an unknown status as it came from the backend", () => {
    const { container } = renderWithClient(<RegistrationStatusBadge status="Waitlisted" />);
    expect(screen.getByText("Waitlisted")).toBeInTheDocument();
    expect(container.querySelector("svg")).toBeNull();
  });
});
