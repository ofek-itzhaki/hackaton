import { expect, test } from "vitest";
import { direction } from "./direction";

test("Hebrew stays right to left when it starts with a device name", () => {
  expect(direction("SW-01 מדווח על שגיאות CRC חדשות בפורט")).toBe("rtl");
  expect(direction("Check the transceiver on SW-01")).toBe("ltr");
  expect(direction("1. פתיחת חקירה")).toBe("rtl");
});
