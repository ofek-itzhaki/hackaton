import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { describe, expect, it } from "vitest";

/*
 * Keeps one look while many people add screens. DESIGN.md explains the rules.
 * A budget below only goes down: lower it in the change that removes the old CSS.
 */
const LEGACY_CSS_BYTES = 58_100;
const DRAWING_COLOURS = 34;

const src = join(process.cwd(), "src");
function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? files(path) : [path];
  });
}
const all = files(src).map((path) => relative(src, path).split(sep).join("/"));
const code = all.filter(
  (f) => /\.(tsx|jsx|ts)$/.test(f) && !/\.test\./.test(f),
);
const read = (file: string) => readFileSync(join(src, file), "utf8");

describe("one design system", () => {
  it("has no stylesheet besides the theme and the old ones being retired", () => {
    expect(all.filter((f) => f.endsWith(".css")).sort()).toEqual([
      "app/globals.css",
      "app/legacy/blocks.css",
      "app/legacy/incidents.css",
      "app/legacy/panels.css",
      "app/legacy/workspace.css",
    ]);
  });

  it("does not grow the old stylesheets", () => {
    const bytes = all
      .filter((f) => f.startsWith("app/legacy/"))
      // Measure the bytes committed to Git, independent of Windows CRLF checkout.
      .reduce(
        (sum, f) => sum + Buffer.byteLength(read(f).replaceAll("\r\n", "\n")),
        0,
      );
    expect(bytes).toBeLessThanOrEqual(LEGACY_CSS_BYTES);
  });

  it("uses only colours of the theme in classes", () => {
    const palette =
      /\b(?:bg|text|border|ring|outline|fill|stroke|from|to|via|decoration|shadow)-(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d{2,3}\b/;
    const found = code.filter(
      (f) => palette.test(read(f)) || /\bdark:/.test(read(f)),
    );
    expect(found).toEqual([]);
  });

  it("adds no colour values to feature code", () => {
    // The ones that exist draw vendor logos, routes and the Atlas animation.
    const count = code
      .filter((f) => f.startsWith("features/"))
      .reduce(
        (n, f) => n + (read(f).match(/#[0-9a-fA-F]{3,8}\b/g)?.length ?? 0),
        0,
      );
    expect(count).toBeLessThanOrEqual(DRAWING_COLOURS);
  });

  it("shows every shared control on the /ui page", () => {
    const gallery = read("app/ui/page.tsx");
    const missing = all
      .filter((f) => f.startsWith("components/ui/"))
      .map((f) => f.slice("components/ui/".length).replace(/\.tsx$/, ""))
      // A label is shown through Field.
      .filter((name) => name !== "label")
      .filter((name) => !gallery.includes(`@/components/ui/${name}"`));
    expect(missing).toEqual([]);
  });
});
