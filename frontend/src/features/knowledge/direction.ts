/**
 * Right to left when most letters are Hebrew. `dir="auto"` reads only the first letter,
 * so a Hebrew sentence that starts with SW-01 would be laid out left to right.
 */
export function direction(text: string): "rtl" | "ltr" {
  const hebrew = text.match(/[\u0590-\u05FF]/g)?.length ?? 0;
  const latin = text.match(/[A-Za-z]/g)?.length ?? 0;
  return hebrew > latin ? "rtl" : "ltr";
}

const TOKEN = "[A-Za-z0-9](?:[\\w\\-./:=%]*[A-Za-z0-9%])?";
const WORD = `\\(?(?=[\\w\\-./:=%]*[A-Za-z])${TOKEN}\\)?`;
// probe_a_ms=5, "Storage (NetApp)" and "interactive CLI" each stay one run. A full stop ends it.
const LATIN = new RegExp(`\\(?${TOKEN}\\)?(?:,? ${WORD})*`, "g");

function count(text: string, mark: string): number {
  return text.split(mark).length - 1;
}

/**
 * The text cut into Hebrew and Latin runs, in order. Inside right-to-left text each Latin
 * run has to be isolated, or "warning. NA-01" is laid out as one piece across two sentences.
 */
export function runs(text: string): { text: string; latin: boolean }[] {
  const parts: { text: string; latin: boolean }[] = [];
  let end = 0;
  for (const match of text.matchAll(LATIN)) {
    let run = match[0];
    let start = match.index;
    // A bracket whose other half is Hebrew text stays outside the run.
    while (run.endsWith(")") && count(run, ")") > count(run, "(")) run = run.slice(0, -1);
    if (run.startsWith("(") && count(run, "(") > count(run, ")")) {
      run = run.slice(1);
      start += 1;
    }
    // A bare number follows the direction of the sentence on its own.
    if (!/[A-Za-z]/.test(run)) continue;
    if (start > end) parts.push({ text: text.slice(end, start), latin: false });
    parts.push({ text: run, latin: true });
    end = start + run.length;
  }
  if (end < text.length) parts.push({ text: text.slice(end), latin: false });
  return parts;
}
