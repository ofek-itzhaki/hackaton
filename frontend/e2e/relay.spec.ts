import { test, expect } from "@playwright/test";

test("investigate, attach context, chat and switch cases", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => {
    errors.push(e.message);
    console.log(e.message);
  });
  page.on("response", (r) => {
    if (r.status() >= 400) console.log(r.status(), r.url());
  });
  await page.goto("/");
  const scenario = page.getByLabel("Scenario");
  await expect(scenario).toHaveValue("INC-0043", { timeout: 20000 });
  await expect(page.getByLabel("Investigation map")).toBeVisible();
  await expect(page.getByText(/Its port recorded/)).toBeVisible();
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
  await page.getByLabel("Ask Atlas").fill("zebraprobe");
  await button("Send").click();
  await expect(page.locator(".history article")).toContainText("team 17");
  await button("Knowledge").click();
  page.once("dialog", (d) => d.accept());
  await button("Delete " + name).click();
  await expect(button("Delete " + name)).toHaveCount(0);
  await button("Investigations").click();
  const stream = page.waitForResponse((r) =>
    r.url().includes("/stream?after="),
  );
  await button("Run checks").click();
  expect((await stream).status()).toBe(200);
  await expect(page.getByText("Review complete", { exact: true })).toBeVisible({
    timeout: 10000,
  });
  await scenario.selectOption("INC-0044");
  await expect(page.getByText(/Redundancy lost, writes stable/)).toBeVisible();
  await expect(page.locator(".history article")).toHaveCount(0);
  await button("Incident report").click();
  await expect(page.getByText(/At \+90 s, CP-02/)).toBeVisible();
  await scenario.selectOption("INC-0045");
  await page.getByText("Inspect SRV-01 and compare the servers").click();
  await expect(page.getByText("SRV-01 · slow")).toBeVisible();
  await button("SRV-02").click();
  await expect(page.getByText("SRV-02 · healthy")).toBeVisible();
  await button("Investigation menu").click();
  await page.getByText("Compare samples", { exact: true }).first().click();
  await expect(page.getByText(/SRV-01 waited 235/)).toBeVisible();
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
  const loaded = page.waitForResponse(
    (r) => r.ok() && r.url().endsWith("/INC-0045/runs"),
  );
  await page.getByLabel("Scenario").selectOption("INC-0045");
  await loaded;
  const run = await send();
  expect(await send()).toBe(run);
  await expect(page.locator(".run-indicator")).toBeVisible({ timeout: 9500 });
  await page.getByLabel("Investigations", { exact: true }).click();
  await expect(page.locator("option[value='" + run + "']")).toHaveCount(1);
  await expect(
    page.getByText("The delay starts on SRV-01", { exact: true }),
  ).toBeVisible({ timeout: 10000 });
  await expect(
    page.getByText("Review complete", { exact: true }),
  ).toBeVisible();
});

test("mobile keeps composer, map and document actions accessible", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByLabel("Ask Atlas")).toBeVisible();
  await expect(page.getByLabel("Investigation map")).toBeVisible();
  await page.getByLabel("Knowledge", { exact: true }).click();
  await expect(page.getByLabel("Upload context file")).toBeAttached();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});
