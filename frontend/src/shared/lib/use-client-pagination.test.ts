import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { useClientPagination } from "./use-client-pagination";

const range = (length: number) => Array.from({ length }, (_, index) => index + 1);

describe("useClientPagination", () => {
  it("slices the list into pages", () => {
    const items = range(45);
    const { result } = renderHook(() => useClientPagination(items, 20));
    expect(result.current).toMatchObject({ page: 1, pageCount: 3, total: 45 });
    act(() => result.current.setPage(3));
    expect(result.current.pageItems).toEqual([41, 42, 43, 44, 45]);
  });

  it("moves back to the last page when filtering shrinks the list", () => {
    const { result, rerender } = renderHook(({ items }) => useClientPagination(items, 10), {
      initialProps: { items: range(30) },
    });
    act(() => result.current.setPage(3));
    rerender({ items: range(12) });
    expect(result.current.page).toBe(2);
    expect(result.current.pageItems).toEqual([11, 12]);
  });

  it("keeps one empty page for an empty list", () => {
    const { result } = renderHook(() => useClientPagination<number>([], 10));
    expect(result.current).toMatchObject({ page: 1, pageCount: 1, total: 0, pageItems: [] });
  });
});
