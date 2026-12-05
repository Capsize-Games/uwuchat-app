// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { renderHook } from "@testing-library/react";

import { useAppVersion } from "./useAppVersion";

describe("useAppVersion", () => {
  it("is the UwUChat product version, not the engine one", () => {
    const { result } = renderHook(() => useAppVersion());
    expect(result.current).toBe("0.1.0");
    expect(`UwUChat ${result.current}`).toBe("UwUChat 0.1.0");
  });
});
