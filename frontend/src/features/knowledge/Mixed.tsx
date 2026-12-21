import { direction, runs } from "./direction";

/** Hebrew text with its device names, metrics and English terms each kept in reading order. */
export function Mixed({ text }: { text: string }) {
  if (direction(text) === "ltr") return text;
  return runs(text).map((run, i) =>
    run.latin ? (
      <bdi key={i} dir="ltr">
        {run.text}
      </bdi>
    ) : (
      run.text
    ),
  );
}
