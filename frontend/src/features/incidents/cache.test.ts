import { expect, it, vi } from "vitest";
import { makeQueryClient } from "@/lib/query-client";
import { knowledgeQueries, knowledgeKeys } from "../knowledge/queries";
import { incidentQueries } from "./queries";
import { mergeDelivery, mergeEvent } from "./stream";
import type { Schema } from "@/lib/api";

it("keeps matching terms in different incident scopes separate", async () => {
  const cache = makeQueryClient();
  const a = knowledgeQueries.search("one", "cpu").queryKey;
  const b = knowledgeQueries.search("two", "cpu").queryKey;
  const r = incidentQueries.report("two").queryKey;
  cache.setQueryData(a, []);
  cache.setQueryData(r, {} as Schema["Report"]);
  expect(cache.getQueryData(b)).toBeUndefined();
  await cache.invalidateQueries({ queryKey: knowledgeKeys.all });
  expect(cache.getQueryState(a)?.isInvalidated).toBe(true);
  expect(cache.getQueryState(r)?.isInvalidated).toBe(false);
  expect(knowledgeQueries.search("one", " ").enabled).toBe(false);
  cache.clear();
});

it("merges resumed events in order without duplicating cached rows", () => {
  const one: Schema["Event"] = {
    type: "investigation.started",
    seq: 1,
    label: "Start",
  };
  const two: Schema["Event"] = { type: "tool.started", seq: 2, label: "Check" };
  const rows = mergeEvent([two], one);
  expect(rows).toEqual([one, two]);
  expect(mergeEvent(rows, two)).toBe(rows);
});

it("deduplicates simultaneous readers of the same query", async () => {
  const cache = makeQueryClient();
  const queryFn = vi.fn(async () => 1);
  const options = {
    queryKey: incidentQueries.report("one").queryKey,
    queryFn,
  };
  expect(
    await Promise.all([cache.fetchQuery(options), cache.fetchQuery(options)]),
  ).toEqual([1, 1]);
  expect(queryFn).toHaveBeenCalledTimes(1);
  cache.clear();
});

it("adds a streamed alert once, after the ones already read", () => {
  const alert = (id: string) =>
    ({ id, fingerprint: id, status: "firing" }) as Schema["StoredAlert"];
  const rows = mergeDelivery([alert("a")], alert("b"));
  expect(rows.map((r) => r.id)).toEqual(["a", "b"]);
  expect(mergeDelivery(rows, alert("a"))).toBe(rows);
  expect(incidentQueries.deliveries("INC-1").queryKey).not.toEqual(
    incidentQueries.alerts("INC-1").queryKey,
  );
});
