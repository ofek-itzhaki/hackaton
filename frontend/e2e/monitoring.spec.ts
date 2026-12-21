import { expect, test } from "@playwright/test";

for (const width of [390, 1440]) {
  test(
    "Connect and remove a monitoring server at " + width,
    async ({ page }) => {
      await page.setViewportSize({ width, height: 850 });
      await page.emulateMedia({ reducedMotion: "reduce" });
      let saved: Record<string, unknown> | undefined;
      await page.route("**/api/monitoring", (route) =>
        route.fulfill({ json: saved ? [saved] : [] }),
      );
      await page.route("**/api/monitoring/DC-01", (route) => {
        if (route.request().method() === "DELETE") {
          saved = undefined;
          return route.fulfill({ status: 204 });
        }
        const body = route.request().postDataJSON();
        saved = {
          datacenter_id: "DC-01",
          url: body.url,
          mcp_url: body.mcp_url,
          token_set: false,
          loki_uid: body.loki_uid,
        };
        return route.fulfill({ json: saved });
      });
      await page.route("**/api/monitoring/DC-01/check", (route) =>
        route.fulfill({ json: ["logs", "metrics", "traces"] }),
      );
      await page.goto("/devices");
      const tab = page.getByRole("tab", { name: "Components" });
      await tab.focus();
      await tab.press("ArrowRight");
      const row = page
        .getByRole("listitem")
        .filter({ hasText: "DC-01" })
        .filter({
          has: page.getByRole("button", { name: "Connect", exact: true }),
        });
      await row.getByRole("button", { name: "Connect", exact: true }).click();
      await page.getByLabel("Grafana URL").fill("https://grafana.example");
      await page.getByLabel("MCP server URL").fill("https://mcp.example/mcp");
      await page.getByText("Data source UIDs (optional)").click();
      await page.getByLabel("Loki", { exact: true }).fill("logs-1");
      await page.getByRole("button", { name: "Save" }).click();
      await page.getByRole("button", { name: "Test connection" }).click();
      await expect(page.getByText(/Read tools available/)).toBeVisible();
      await page.getByRole("button", { name: "Edit", exact: true }).click();
      await page.getByText("Data source UIDs (optional)").click();
      await expect(page.getByLabel("Loki", { exact: true })).toHaveValue(
        "logs-1",
      );
      await page.getByRole("button", { name: "Cancel" }).click();
      page.once("dialog", (dialog) => dialog.accept());
      await page
        .getByRole("button", { name: "Disconnect", exact: true })
        .click();
      await expect(
        page.getByRole("button", { name: "Test connection" }),
      ).toHaveCount(0);
      await tab.click();
      await expect(
        page.getByText("SW-01", { exact: true }).first(),
      ).toBeVisible();
    },
  );
}

test("Save a Grafana for alert polling without an MCP server", async ({
  page,
}) => {
  let saved: Record<string, unknown> | undefined;
  let sent: Record<string, unknown> | undefined;
  await page.route("**/api/monitoring", (route) =>
    route.fulfill({ json: saved ? [saved] : [] }),
  );
  await page.route("**/api/monitoring/DC-01", (route) => {
    sent = route.request().postDataJSON();
    saved = { datacenter_id: "DC-01", token_set: false, ...sent };
    return route.fulfill({ json: saved });
  });
  await page.goto("/devices");
  await page.getByRole("tab", { name: "Monitoring" }).click();
  const row = page.getByRole("listitem").filter({ hasText: "DC-01" });
  await row.getByRole("button", { name: "Connect", exact: true }).click();
  await page.getByLabel("Grafana URL").fill("http://10.0.70.34:3000");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(row.getByText("Polling alerts")).toBeVisible();
  expect(sent?.mcp_url).toBeNull();
  await expect(row.getByText(/No MCP server/)).toBeVisible();
  await expect(
    row.getByRole("button", { name: "Test connection" }),
  ).toHaveCount(0);
});
