import { expect, it } from "vitest";
import { reachedAt } from "./finale";

it("lights near devices before far ones, within the wave", () => {
  expect(reachedAt(0)).toBe(0);
  expect(reachedAt(0.3)).toBeLessThan(reachedAt(0.8));
  expect(reachedAt(1)).toBe(1);
  expect(reachedAt(1.2)).toBe(1);
});
