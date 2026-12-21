import {
  test,
  expect,
  type Page,
  type APIRequestContext,
} from "@playwright/test";

// Leaves the open incident with a finished run, whatever the database held.
async function finishRun(page: Page, request: APIRequestContext) {
  const incident_id = page.url().split("#incident/")[1];
  await expect(page.getByLabel("Incident tools")).toBeVisible({
    timeout: 20000,
  });
  await request.post("/api/investigations", { data: { incident_id } });
  await expect(page.getByText("Live", { exact: true })).toBeVisible({
    timeout: 9000,
  });
  await expect(page.locator(".status.done")).toBeVisible({ timeout: 30000 });
}

test("investigate, attach context, chat and switch cases", async ({
  page,
  request,
}) => {
  test.setTimeout(150000);
  const errors: string[] = [];
  page.on("pageerror", (e) => {
    errors.push(e.message);
    console.log(e.message);
  });
  page.on("response", (r) => {
    if (r.status() >= 400) console.log(r.status(), r.url());
  });
  await page.goto("/");
  // The app opens on the home screen, with the latest reports one click away.
  const recent = page.getByRole("heading", { name: "Recent documents" });
  await expect(recent).toBeVisible();
  await page.locator("[data-incident-row='INC-0043']").click();
  await expect(page).toHaveURL(/INC-0043$/);
  // The Relay mark leads back home.
  await page.getByRole("link", { name: "Relay home" }).click();
  await expect(recent).toBeVisible();
  await page.locator("[data-incident-row='INC-0043']").click();
  await expect(page).toHaveURL(/INC-0043$/);
  await finishRun(page, request);
  await expect(page.getByLabel("Investigation map")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Writes slowed on one path" }),
  ).toBeVisible();
  if (process.env.RELAY_SCREEN)
    await expect(page.locator(".atlas-speech")).toBeVisible();
  if (process.env.RELAY_SCREEN)
    await page.screenshot({ path: process.env.RELAY_SCREEN });
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await button("Knowledge").click();
  // What Atlas used comes first. The whole Library is one step further.
  await expect(page.locator(".used")).toContainText("ontap_get");
  await button("All documents").click();
  const name = "check-" + Date.now() + ".md";
  await page.getByLabel("Upload context file").setInputFiles({
    name,
    mimeType: "text/markdown",
    buffer: Buffer.from("zebraprobe calls team 17"),
  });
  await expect(button("Delete " + name)).toBeVisible();
  await page.getByLabel("Search documents").fill("zebraprobe");
  await button("Search").click();
  // A match shows its passage after a click.
  await button(name).click();
  await expect(page.getByText("zebraprobe calls team 17")).toBeVisible();
  await button("Back to investigation").click();
  await page.getByLabel("Ask Atlas").fill("zebraprobe");
  await button("Send").click();
  await expect(page.locator(".history article")).toContainText("team 17");
  await button("Knowledge").click();
  await expect(page.locator(".used-item", { hasText: name })).toContainText(
    "zebraprobe",
  );
  await button("All documents").click();
  page.once("dialog", (d) => d.accept());
  await button("Delete " + name).click();
  await expect(button("Delete " + name)).toHaveCount(0);
  await button("Back to investigation").click();
  const stream = page.waitForResponse((r) =>
    r.url().includes("/stream?after="),
  );
  await button("Investigation menu").click();
  await page.getByText("Check again", { exact: true }).click();
  expect((await stream).status()).toBe(200);
  await expect(page.locator(".status.done")).toBeVisible({ timeout: 30000 });
  // Text and one artifact. The checks are listed under Knowledge.
  await expect(page.locator(".live-run")).toHaveCount(0);
  await expect(page.locator(".report-card")).toHaveCount(1);
  await expect(page.locator(".thread .ui-tcl")).toHaveCount(0);
  // The next check runs from the chat, and its result becomes part of it.
  await button("Compare optical readings").click();
  await expect(page.locator(".history article").last()).toContainText(
    "Simulated reading",
    { timeout: 12000 },
  );
  await expect(button("Compare optical readings")).toHaveCount(0);
  // A new run must not drop the conversation.
  await expect(page.locator(".history article").first()).toContainText(
    "team 17",
  );
  await page.goto("/#incident/INC-0044");
  await finishRun(page, request);
  await expect(
    page.getByRole("heading", { name: /Redundancy lost/ }),
  ).toBeVisible();
  await expect(page.locator(".history article")).toHaveCount(0);
  // The report opens by itself. Once closed, the card opens it again.
  await expect(button("Download report")).toBeVisible();
  await button("Close panel").click();
  await expect(button("Download report")).toBeHidden();
  await page.getByRole("button", { name: "Open report" }).click();
  await expect(button("Download report")).toBeVisible();
  await expect(page.getByText(/At \+90 s, CP-02/)).toBeVisible();
  // A person confirms what fixed it, and the report joins Knowledge once.
  // A person can say the report's advice was not the fix.
  await button("Mark as solved").click();
  await page.getByRole("radio", { name: "No, another way" }).click();
  await page.getByLabel("What fixed it").fill("Restarted CP-02");
  const sent = page.waitForRequest((r) => r.url().endsWith("/solved"));
  await button("Add to Knowledge").click();
  expect((await sent).postDataJSON().report_helped).toBe(false);
  await expect(page.getByText("Added to Knowledge")).toBeVisible();
  await button("Open in Library").click();
  const solvedHere = page.locator(".lib-card", { hasText: "Solved here" });
  await expect(solvedHere.first()).toContainText("INC-0044 · Solved fault");
  const before = await solvedHere.count();
  page.once("dialog", (d) => d.accept());
  await solvedHere
    .first()
    .getByRole("button", { name: /^Delete/ })
    .click();
  await expect(solvedHere).toHaveCount(before - 1);
  await page.goto("/#incident/INC-0045");
  await finishRun(page, request);
  await page.locator(".guide .mention").first().click();
  await expect(page.getByText("SRV-01 · slow")).toBeVisible();
  await button("SRV-02").click();
  await expect(page.getByText("SRV-02 · healthy")).toBeVisible();
  await button("Investigation menu").click();
  await page.getByText("Compare samples", { exact: true }).click();
  await expect(page.getByText("Server health")).toBeVisible();
  expect(errors).toEqual([]);
});

const ring = async (request: APIRequestContext, incident_id: string) => {
  const alert = {
    fingerprint: "demo-" + Date.now(),
    startsAt: new Date().toISOString(),
    labels: { incident_id },
  };
  const send = async (status = "firing") => {
    const r = await request.post("/api/webhooks/grafana", {
      data: { alerts: [{ ...alert, status }] },
    });
    expect(r.status()).toBe(202);
    return (await r.json())[0]?.id;
  };
  const run = await send();
  return { run, again: send, resolve: () => send("resolved") };
};

test("Atlas picks up a new call, greets in its chat and investigates", async ({
  page,
  request,
}) => {
  await page.goto("/#incident/INC-0043");
  await finishRun(page, request);
  const call = await ring(request, "INC-0045");
  expect(await call.again()).toBe(call.run);
  const row = page.locator("[data-incident-row='INC-0045']");
  await expect(row).toContainText("New call", { timeout: 9500 });
  await expect(row).toContainText("Atlas is on it");
  await expect(page.locator(".call-flight[data-step='reading']")).toBeVisible();
  // Atlas brings the reader to the new chat. The checks wait for its greeting.
  await expect(page).toHaveURL(/INC-0045$/);
  await expect(page.locator(".live-run")).toHaveCount(0);
  await expect(page.getByText(/^Got the call from DC-01/)).toBeVisible();
  await expect(page.locator(".live-thought").first()).toBeVisible();
  await expect(row).toContainText("Investigating");
  await expect(page.locator(".status.done")).toBeVisible({
    timeout: 30000,
  });
  await expect(row).toContainText("Checked");
  await call.resolve();
  await expect(row).toContainText("Resolved");
});

test("the sidebar can simulate a call", async ({ page, request }) => {
  await page.goto("/#incident/INC-0043");
  await finishRun(page, request);
  await page.getByRole("button", { name: "Simulate call" }).click();
  await expect(page.locator(".chat-row[data-call]")).toBeVisible();
  await expect(page.getByText(/^Got the call from/)).toBeVisible({
    timeout: 9500,
  });
  await expect(page.locator(".live-run.active")).toBeVisible({ timeout: 9500 });
  await expect(page.locator(".status.done")).toBeVisible({
    timeout: 30000,
  });
});

test("a call never takes the reader away from a draft", async ({
  page,
  request,
}) => {
  await page.goto("/#incident/INC-0043");
  await finishRun(page, request);
  await page.getByLabel("Ask Atlas").fill("Half a question");
  const call = await ring(request, "INC-0045");
  const row = page.locator("[data-incident-row='INC-0045']");
  await expect(row).toContainText("Atlas is on it", { timeout: 9500 });
  await expect(row).toContainText("Investigating", { timeout: 9500 });
  await expect(page).toHaveURL(/INC-0043$/);
  // Each chat keeps its own draft.
  await row.click();
  await expect(page.getByLabel("Ask Atlas")).toHaveValue("");
  await page.locator("[data-incident-row='INC-0043']").click();
  await expect(page.getByLabel("Ask Atlas")).toHaveValue("Half a question");
  await call.resolve();
});

test("an answer reaches its own chat after switching away", async ({
  page,
}) => {
  await page.goto("/#incident/INC-0043");
  await page.getByLabel("Ask Atlas").fill("Is standby a fault?");
  await page.locator(".composer .send").click();
  await page.locator("[data-incident-row='INC-0044']").click();
  await expect(page.locator("main[data-incident='INC-0044']")).toBeVisible();
  await expect(page.locator(".history > *")).toHaveCount(0);
  await page.locator("[data-incident-row='INC-0043']").click();
  await expect(page.locator(".history .bubble")).toHaveCount(1);
  await expect(page.locator(".history article")).toContainText("standby", {
    timeout: 9000,
  });
});

test("mobile keeps composer, map and document actions accessible", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/#incident/INC-0044");
  await page.getByLabel("Show incidents").click();
  await page.locator("[data-incident-row='INC-0043']").click();
  await expect(page.getByLabel("Incidents", { exact: true })).toBeHidden();
  await expect(page.getByLabel("Ask Atlas")).toBeVisible();
  await expect(page.getByLabel("Investigation map")).toBeVisible();
  await page.getByLabel("Knowledge", { exact: true }).click();
  await page.getByRole("button", { name: "All documents" }).click();
  await expect(page.getByLabel("Upload context file")).toBeAttached();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});

test("Atlas never skips across the map without a transition", async ({
  page,
  request,
}) => {
  const watch = () =>
    page.evaluate(() => {
      const face = document.querySelector(".atlas-flyer")!;
      const sparks = document.querySelector<HTMLCanvasElement>(".atlas-warp")!;
      const wave = document.querySelector<HTMLCanvasElement>(".atlas-finale")!;
      const seen = { warped: false, finale: false, skipped: 0 };
      Object.assign(window, { seen });
      let last = face.getBoundingClientRect();
      let warping = false;
      const tick = () => {
        const now = face.getBoundingClientRect();
        const active = sparks.width > 0;
        seen.warped ||= active;
        seen.finale ||= wave.width > 0;
        if (!active && !warping)
          seen.skipped = Math.max(
            seen.skipped,
            Math.hypot(now.x - last.x, now.y - last.y),
          );
        last = now;
        warping = active;
        requestAnimationFrame(tick);
      };
      tick();
    });
  const seen = () =>
    page.evaluate(
      () =>
        (
          window as unknown as {
            seen: { warped: boolean; finale: boolean; skipped: number };
          }
        ).seen,
    );
  await page.goto("/#incident/INC-0045");
  await page.getByLabel("Incident tools").waitFor();
  await watch();
  await finishRun(page, request);
  await page.waitForTimeout(1200);
  expect((await seen()).warped).toBe(true);
  expect((await seen()).finale).toBe(true);
  expect((await seen()).skipped).toBeLessThan(10);

  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.reload();
  await page.getByLabel("Incident tools").waitFor();
  await watch();
  await finishRun(page, request);
  expect(await seen()).toEqual({ warped: false, finale: false, skipped: 0 });
});

test("the chat glides to new messages and respects a reader", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 640 });
  await page.goto("/#incident/INC-0043");
  const thread = page.locator(".thread");
  const left = () =>
    thread.evaluate((el) => el.scrollHeight - el.scrollTop - el.clientHeight);
  for (let i = 1; i <= 3; i++) {
    await page.getByLabel("Ask Atlas").fill("Is standby a fault?");
    await page.locator(".composer .send").click();
    await expect(page.locator(".history article")).toHaveCount(i, {
      timeout: 9000,
    });
  }
  await expect.poll(left, { timeout: 6000 }).toBeLessThan(2);
  await thread.hover();
  await page.mouse.wheel(0, -300);
  await page.waitForTimeout(500);
  expect(await left()).toBeGreaterThan(100);
});

test("an incident opens when its evidence is empty or does not load", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  let broken = true;
  const answer = (path: string, body: object) =>
    page.route(path, (route) =>
      broken
        ? route.fulfill({ status: 503, json: { detail: "Unavailable" } })
        : route.fulfill({ json: body }),
    );
  await answer("**/api/incidents/INC-0043/report", {
    incident_id: "INC-0043",
    status: "pending",
    findings: [],
    recovery: "",
  });
  await answer("**/api/incidents/INC-0043/snapshot", {
    mode: "live",
    telemetry_run_id: "",
    samples: [],
    lldp: [],
    interfaces: [],
    hosts: {},
    gateway: {},
  });
  await answer("**/api/topology?*", { devices: [], links: [] });
  await page.goto("/#incident/INC-0043");
  const notice = page.getByText("Some of the evidence did not load.");
  await expect(notice).toBeVisible({ timeout: 30000 });
  await expect(page.getByText("No measurements yet")).toBeVisible();
  broken = false;
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(notice).toHaveCount(0);
  const device = page.locator('[data-equipment="SW-01"]');
  await expect(device).toContainText("Not measured");
  await page.getByLabel("Ask Atlas").fill("Why?");
  expect(errors).toEqual([]);
});

test("switching chats moves only the conversation and opens the report", async ({
  page,
  request,
}) => {
  test.setTimeout(90000);
  for (const id of ["INC-0043", "INC-0044"]) {
    await page.goto("/#incident/" + id);
    await finishRun(page, request);
  }
  const report = page.getByRole("button", { name: "Download report" });
  await expect(report).toBeVisible();
  // Let the report that just opened settle, so only the switch is measured.
  await page.waitForTimeout(1500);
  const moved = await page.evaluate(async () => {
    // An animation found in one frame only was ended before it was painted.
    const frames = new Map<Animation, number>();
    document
      .querySelector<HTMLElement>("[data-incident-row='INC-0043']")!
      .click();
    const until = performance.now() + 900;
    while (performance.now() < until) {
      await new Promise(requestAnimationFrame);
      for (const a of document.getAnimations()) {
        const { target } = a.effect as KeyframeEffect;
        const endless = a.effect!.getComputedTiming().endTime === Infinity;
        if (a.playState !== "running" || endless) continue;
        if (
          target?.matches("main, .shell") ||
          target?.closest(
            ".work, .sheet, .history, .report-card, .live-run, .loading",
          )
        )
          frames.set(a, (frames.get(a) ?? 0) + 1);
      }
    }
    return [...frames]
      .filter(([, n]) => n > 1)
      .map(([a]) =>
        (a.effect as KeyframeEffect).target?.outerHTML.slice(0, 90),
      );
  });
  expect(moved).toEqual([]);
  await expect(page.locator("main[data-incident='INC-0043']")).toBeVisible();
  await expect(page.locator(".pin").first()).toBeVisible();
  await expect(report).toBeVisible();
  // Opening by itself never takes the keyboard.
  await expect(page.locator(".sheet")).not.toBeFocused();
  // A report that was closed stays closed for that run.
  await page.getByRole("button", { name: "Close panel" }).click();
  await page.locator("[data-incident-row='INC-0044']").click();
  await expect(report).toBeVisible();
  await page.locator("[data-incident-row='INC-0043']").click();
  await expect(page.locator("main[data-incident='INC-0043']")).toBeVisible();
  await expect(report).toBeHidden();
});

test("a new chat answers from the logs of every datacenter", async ({
  page,
}) => {
  await page.goto("/#incident/INC-0043");
  await page.getByRole("button", { name: "New chat" }).click();
  await expect(page).toHaveURL(/#chat\//);
  await page.getByRole("button", { name: "Which devices had errors?" }).click();
  const lines = page.locator(".log-lines li");
  await expect(lines.first()).toBeVisible({ timeout: 12000 });
  await expect(page.locator(".log-lines")).toContainText("SW-01");
  await expect(page.locator(".log-lines")).toContainText("DC-02");
  await page.getByLabel("Ask Atlas").fill("מה קרה ב-SW-01?");
  await page.keyboard.press("Enter");
  await expect(page.locator(".log-lines")).toHaveCount(2, { timeout: 12000 });
  // The chat stays in the sidebar and keeps its answers.
  await page.locator("[data-incident-row='INC-0044']").click();
  await expect(page.locator("main[data-incident='INC-0044']")).toBeVisible();
  await page.getByRole("link", { name: "Which devices had errors?" }).click();
  await expect(page.locator(".history article")).toHaveCount(2);
  // Another new chat starts empty.
  await page.getByRole("button", { name: "New chat" }).click();
  await expect(page.locator(".history > *")).toHaveCount(0);
});
