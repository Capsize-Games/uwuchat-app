import { describe, it, expect } from "vitest";
import { registerScreen } from "./registerScreen";

describe("registerScreen", () => {
  it("keeps the hosted order when not local", () => {
    expect(registerScreen(false, false, false)).toBe("agreements");
    expect(registerScreen(false, false, true)).toBe("agreements");
    expect(registerScreen(false, true, false)).toBe("providers");
    expect(registerScreen(false, true, true)).toBe("form");
  });

  it("shows the email form at once when local", () => {
    expect(registerScreen(true, false, false)).toBe("form");
    expect(registerScreen(true, false, true)).toBe("form");
    expect(registerScreen(true, true, false)).toBe("form");
    expect(registerScreen(true, true, true)).toBe("form");
  });
});
