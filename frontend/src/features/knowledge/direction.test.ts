import { expect, test } from "vitest";
import { direction, runs } from "./direction";

test("Hebrew stays right to left when it starts with a device name", () => {
  expect(direction("SW-01 מדווח על שגיאות CRC חדשות בפורט")).toBe("rtl");
  expect(direction("Check the transceiver on SW-01")).toBe("ltr");
  expect(direction("1. פתיחת חקירה")).toBe("rtl");
});

test("each Latin run is cut out of a Hebrew sentence, and a full stop ends it", () => {
  const latin = (text: string) =>
    runs(text)
      .filter((run) => run.latin)
      .map((run) => run.text);
  expect(latin("אין סימני impact או warning. NA-01 ו-NA-02 חסרים")).toEqual([
    "impact",
    "warning",
    "NA-01",
    "NA-02",
  ]);
  expect(latin("זמן הכתיבה היה 5ms (probe_a_ms=5, probe_b_ms=5).")).toEqual([
    "5ms (probe_a_ms=5, probe_b_ms=5)",
  ]);
  expect(latin("פתחו קריאה לצוות Storage (NetApp) (ראו NA-01) עם 600 שגיאות")).toEqual([
    "Storage (NetApp)",
    "NA-01",
  ]);
  const text = "ב-sw01_crc נרשמו 600 שגיאות, כיבוי מ-interactive CLI.";
  expect(runs(text).map((run) => run.text).join("")).toBe(text);
});
