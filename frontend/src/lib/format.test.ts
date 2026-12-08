import { describe, expect, it } from "vitest";
import { formatMg, formatStars } from "./format";

describe("formatMg", () => {
  it("shows whole mg", () => {
    expect(formatMg(80)).toBe("80 mg");
    expect(formatMg(95.484)).toBe("95 mg");
    expect(formatMg(399.6)).toBe("400 mg");
    expect(formatMg(0)).toBe("0 mg");
    expect(formatMg(0.2)).toBe("0 mg");
  });
});

describe("formatStars", () => {
  it("shows 1 decimal", () => {
    expect(formatStars(4.666666666666667)).toBe("4.7");
    expect(formatStars(4)).toBe("4.0");
    expect(formatStars(3.25)).toBe("3.3");
  });
});
