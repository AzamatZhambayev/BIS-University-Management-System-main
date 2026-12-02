import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderWithClient } from "../../../tests/utils";

import { PageHeader } from "./page-header";

describe("PageHeader", () => {
  it("renders the title as the page's level-one heading", () => {
    renderWithClient(<PageHeader title="Courses" description="All courses" />);
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Courses");
  });

  it("does not add an empty heading when the page supplies its own", () => {
    renderWithClient(<PageHeader title="" crumbs={[{ label: "Courses", href: "/courses" }, { label: "Details" }]} />);
    expect(screen.queryByRole("heading", { level: 1 })).toBeNull();
    expect(screen.getByRole("link", { name: "Courses" })).toBeInTheDocument();
  });
});
