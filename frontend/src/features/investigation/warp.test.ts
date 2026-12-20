import { expect, it } from "vitest";
import { warpFace } from "./warp";

it("hides the face only while it travels as particles", () => {
  expect(warpFace(0)).toMatchObject({ opacity: 1, arrived: false });
  expect(warpFace(0.4)).toMatchObject({ opacity: 0, arrived: false });
  expect(warpFace(0.6)).toMatchObject({ opacity: 0, arrived: true });
  expect(warpFace(1).opacity).toBe(1);
  expect(warpFace(1).ring).toBeCloseTo(1);
  expect(warpFace(1).glow).toBe(0);
});
