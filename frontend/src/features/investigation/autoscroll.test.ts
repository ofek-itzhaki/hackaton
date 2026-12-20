import { expect, it } from "vitest";
import { isAtEnd } from "./autoscroll";

it("follows only a reader who is near the end", () => {
  const chat = { scrollHeight: 1000, clientHeight: 400 };
  expect(isAtEnd({ ...chat, scrollTop: 600 })).toBe(true);
  expect(isAtEnd({ ...chat, scrollTop: 540 })).toBe(true);
  expect(isAtEnd({ ...chat, scrollTop: 300 })).toBe(false);
});
