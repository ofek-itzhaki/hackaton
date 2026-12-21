/**
 * Right to left when most letters are Hebrew. `dir="auto"` reads only the first letter,
 * so a Hebrew sentence that starts with SW-01 would be laid out left to right.
 */
export function direction(text: string): "rtl" | "ltr" {
  const hebrew = text.match(/[\u0590-\u05FF]/g)?.length ?? 0;
  const latin = text.match(/[A-Za-z]/g)?.length ?? 0;
  return hebrew > latin ? "rtl" : "ltr";
}
