import { expect, test } from "@playwright/test";

for (const [component, peer, title] of [
  ["SRV-01", "SW-01", "Slow storage write"],
  ["CP-02", "CP-HA", "HA member down"],
]) {
  test("show grouped alerts for " + component, async ({ page, request }) => {
    const startsAt = new Date().toISOString();
    const alerts = [
      {
        fingerprint: component,
        startsAt,
        labels: { component, alertname: title, severity: "critical" },
      },
      {
        fingerprint: peer,
        startsAt,
        labels: { component: peer, alertname: "Warning", severity: "warning" },
      },
    ];
    const send = (items: unknown[]) =>
      request.post("/api/webhooks/grafana", { data: { alerts: items } });
    const response = await send(alerts);
    expect(response.status()).toBe(202);
    const runs = await response.json();
    expect(runs).toHaveLength(1);
    const id = runs[0].incident_id;
    await page.goto("/#incident/" + id);
    const row = page.locator(`[data-incident-row="${id}"]`);
    await expect(row).toContainText("2 alerts", { timeout: 10000 });
    await page.getByRole("button", { name: "Investigation menu" }).click();
    await page.getByRole("menuitem", { name: "Alerts", exact: true }).click();
    const list = page.getByRole("list", { name: "Incident alerts" });
    await expect(list).toContainText(component);
    await expect(list).toContainText(peer);
    await send([{ ...alerts[1], status: "resolved" }]);
    await expect(list).toContainText("Resolved", { timeout: 9000 });
    await expect(list).toContainText("Firing");
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(list).toBeInViewport();
    await page.keyboard.press("Escape");
    await expect(list).toBeHidden();
  });
}
