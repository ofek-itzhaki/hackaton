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
  // The card, not its label: a finished label still rolls out as a run starts.
  await expect(page.locator(".live-run.done")).toBeVisible({ timeout: 30000 });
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
  await page.getByRole("link", { name: /^DC-01/ }).click();
  await page
    .getByLabel("Recent incidents")
    .getByRole("link", { name: /INC-0043/ })
    .click();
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
  const name = "check-" + Date.now() + ".md";
  await page.getByLabel("Upload context file").setInputFiles({
    name,
    mimeType: "text/markdown",
    buffer: Buffer.from("zebraprobe calls team 17"),
  });
  await expect(button("Delete " + name)).toBeVisible();
  await page.getByLabel("Search documents").fill("zebraprobe");
  await button("Search").click();
  await expect(page.getByText("zebraprobe calls team 17")).toBeVisible();
  await button("Back to investigation").click();
  await page.getByLabel("Ask Atlas").fill("zebraprobe");
  await button("Send").click();
  await expect(page.locator(".history article")).toContainText("team 17");
  await button("Knowledge").click();
  page.once("dialog", (d) => d.accept());
  await button("Delete " + name).click();
  await expect(button("Delete " + name)).toHaveCount(0);
  await button("Back to investigation").click();
  await button("Investigations").click();
  const stream = page.waitForResponse((r) =>
    r.url().includes("/stream?after="),
  );
  await button("Run checks").click();
  expect((await stream).status()).toBe(200);
  await expect(page.getByText("Review complete", { exact: true })).toBeVisible({
    timeout: 30000,
  });
  // A new run must not drop the conversation.
  await expect(page.locator(".history article")).toContainText("team 17");
  await page.goto("/#incident/INC-0044");
  await finishRun(page, request);
  await expect(
    page.getByRole("heading", { name: /Redundancy lost/ }),
  ).toBeVisible();
  await expect(page.locator(".history article")).toHaveCount(0);
  await button("Incident report").click();
  await expect(page.getByText(/At \+90 s, CP-02/)).toBeVisible();
  await page.goto("/#incident/INC-0045");
  await finishRun(page, request);
  await page.locator(".guide .mention").click();
  await expect(page.getByText("SRV-01 · slow")).toBeVisible();
  await button("SRV-02").click();
  await expect(page.getByText("SRV-02 · healthy")).toBeVisible();
  await button("Investigation menu").click();
  await page.getByText("Compare samples", { exact: true }).click();
  await expect(page.getByText("Server health")).toBeVisible();
  expect(errors).toEqual([]);
});

test("a Grafana alert opens one investigation without a chat prompt", async ({
  page,
  request,
}) => {
  const alert = {
    fingerprint: "demo-" + Date.now(),
    startsAt: new Date().toISOString(),
    labels: { incident_id: "INC-0045" },
    status: "firing",
  };
  const send = async () => {
    const r = await request.post("/api/webhooks/grafana", {
      data: { alerts: [alert] },
    });
    expect(r.status()).toBe(202);
    return (await r.json())[0].id;
  };
  await page.goto("/");
  await expect(page.getByRole("link", { name: /^DC-01/ })).toBeVisible();
  const run = await send();
  expect(await send()).toBe(run);
  // The notification appears on the datacenter without a reload.
  const notice = page.getByRole("link", { name: /Slow writes on SRV-01/ });
  await expect(notice).toContainText("Investigating", {
    timeout: 9500,
  });
  await notice.click();
  // The chat joins the run in progress and shows each thought as it arrives.
  await expect(page.getByText("Live", { exact: true })).toBeVisible();
  await expect(page.locator(".run-indicator")).toBeVisible();
  await expect(page.locator(".live-thought").first()).toBeVisible();
  await expect(page.getByText("5 checks complete")).toBeVisible({
    timeout: 30000,
  });
  await page.getByLabel("Investigations", { exact: true }).click();
  await expect(page.locator("option[value='" + run + "']")).toHaveCount(1);
  await expect(
    page.getByText("Review complete", { exact: true }),
  ).toBeVisible();
  await request.post("/api/webhooks/grafana", {
    data: { alerts: [{ ...alert, status: "resolved" }] },
  });
});

test("mobile keeps composer, map and document actions accessible", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByRole("link", { name: /^DC-01/ })).toBeVisible();
  await page.goto("/#incident/INC-0043");
  await expect(page.getByLabel("Ask Atlas")).toBeVisible();
  await expect(page.getByLabel("Investigation map")).toBeVisible();
  await page.getByLabel("Knowledge", { exact: true }).click();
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
