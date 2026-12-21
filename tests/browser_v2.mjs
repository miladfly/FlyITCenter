import { chromium, expect } from "@playwright/test";
import { readFile, mkdir } from "node:fs/promises";
const ids = JSON.parse(
  await readFile("/tmp/fly-v2-browser/fixture.json", "utf8"),
);
const browser = await chromium.launch({
  executablePath: "/usr/bin/chromium",
  headless: true,
  args: ["--no-sandbox"],
});
const context = await browser.newContext({
  viewport: { width: 1440, height: 1000 },
});
const page = await context.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
const shot = async (name) => {
  await page.screenshot({
    path: `/workspace/rooja-it/screenshots/v2-${name}.png`,
    fullPage: true,
  });
};
const nav = async (text) => {
  if (await page.locator(".mobile-toggle").isVisible())
    await page.locator(".mobile-toggle").click();
  await page.locator(".sidebar nav button").filter({ hasText: text }).click();
};
try {
  await page.goto("http://127.0.0.1:3001");
  await page.locator("[name=username]").fill("demo-admin");
  await page.locator("[name=password]").fill("Synthetic-Test-Password-123");
  await page.locator(".auth-box form .primary").click();
  await page.locator(".stats-grid").waitFor();
  await page.getByLabel("Company", { exact: true }).selectOption(ids.company);
  await expect(page.locator(".renewal-alerts>button")).toHaveCount(2);
  // Persian mode shows Persian digits.
  await expect(page.locator(".renewal-alerts")).toContainText("۱۴ روز مانده");
  await mkdir("/workspace/rooja-it/screenshots", { recursive: true });
  await shot("dashboard-fa");
  await page.locator(".topbar .language").click();
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  await nav("Network map");
  await expect(
    page.getByRole("img", { name: "Network topology graph" }),
  ).toBeVisible();
  await page.locator(".map-node").filter({ hasText: "Tehran-Core" }).click();
  await page.getByRole("button", { name: "Inspect ports" }).click();
  await page.locator(".port").filter({ hasText: /^48$/ }).click();
  await expect(page.locator(".port-details")).toContainText("Sophos-HQ");
  await shot("ports");
  await nav("Network map");
  await page.getByRole("button", { name: "Sites, halls & tunnels" }).click();
  await expect(page.locator(".network-canvas")).toContainText("VLAN 20 ↔ 30");
  await shot("locations-light");
  const node = page.locator(".map-node").first();
  const original = await node.getAttribute("transform");
  const box = await node.boundingBox();
  await page.mouse.move(box.x + 80, box.y + 55);
  await page.mouse.down();
  await page.mouse.move(box.x + 140, box.y + 80, { steps: 6 });
  await page.mouse.up();
  await expect(node).not.toHaveAttribute("transform", original);
  await page.getByLabel("Reset layout").click();
  await expect(node).toHaveAttribute("transform", original);

  await page.getByLabel("Toggle dark mode").click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await shot("locations-dark");
  await page.getByRole("button", { name: "Devices & uplinks" }).click();
  await shot("equipment-dark");
  await page.reload();
  await page.locator(".stats-grid").waitFor();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await nav("Clients");
  await page.getByLabel("Search records").fill("demo@example.test");
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await expect(page.locator("tbody")).toContainText("201");
  await expect(page.locator("tbody")).not.toContainText(
    "Synthetic-Email-Secret",
  );
  await page.getByTitle("Reveal email password").click();
  await page
    .locator(".modal [name=password]")
    .fill("Synthetic-Test-Password-123");
  await page.getByRole("button", { name: "Reveal for 20 seconds" }).click();
  await expect(page.locator(".secret-content")).toContainText(
    "Synthetic-Email-Secret-123",
  );
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await nav("Hypervisors & VMs");
  const host = page.locator(".host-card").filter({ hasText: "ESXi-HQ-01" });
  await host.getByRole("button", { name: "Add a VM to this host" }).click();
  await expect(page.locator(".modal [name=hostId]")).toHaveValue(ids.host);
  await expect(page.locator(".modal [name=siteId]")).toHaveValue(ids.hq);
  await page.locator(".modal [name=name]").fill("Browser-Test-VM");
  await page.locator(".modal [name=ip]").fill("10.20.0.99");
  await page.locator(".modal [name=vlanId]").selectOption(ids.v20);
  await page.getByRole("button", { name: "Save record" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(host).toContainText("Browser-Test-VM");
  await shot("hosts-dark");
  await nav("Devices & topology");
  await page.locator(".header-buttons .primary").click();
  await page.getByLabel("Switch template").selectOption("0");
  await expect(page.locator(".modal [name=ports]")).toHaveValue("48");
  await expect(page.locator(".modal [name=model]")).toHaveValue(
    "Cisco Catalyst 2960S-48",
  );
  await page.locator(".modal [name=name]").fill("Browser-Switch");
  await page.locator(".modal [name=siteId]").selectOption(ids.hall4);
  await page.getByRole("button", { name: "Save record" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.locator(".device-tabs")).toContainText("Browser-Switch");
  await nav("Branches & halls");
  await page.locator(".header-buttons .primary").click();
  await page.locator(".modal [name=name]").fill("Browser-Hall");
  await page.locator(".modal [name=parentId]").selectOption(ids.factory);
  await page.getByRole("button", { name: "Save record" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.locator(".location-grid")).toContainText("Browser-Hall");
  await page.getByRole("button", { name: "Import Excel", exact: true }).click();
  await page
    .locator(".modal [name=file]")
    .setInputFiles("/tmp/fly-v2-browser/import-test.xlsx");
  await expect(
    page.getByRole("button", { name: "Review workbook" }),
  ).toBeDisabled();
  await page.locator("[name=importSite]").selectOption(ids.hall1);
  await page.getByRole("button", { name: "Review workbook" }).click();
  await expect(page.locator(".import-report")).toContainText("import-test.xlsx");
  await page.locator("[name=importCompany]").selectOption(ids.other);
  await expect(page.locator(".import-report")).toHaveCount(0);
  await expect(page.locator("[name=importSite]")).toHaveValue("");
  await page.locator("[name=importCompany]").selectOption(ids.company);
  await expect(page.locator("[name=importSite] option")).not.toHaveCount(1);
  await page.locator("[name=importSite]").selectOption(ids.hall1);
  await page.getByRole("button", { name: "Review workbook" }).click();
  await page
    .getByRole("button", { name: "Import accepted records & save report" })
    .click();
  await expect(page.locator(".import-report")).toContainText("Import completed");
  await shot("import-report");
  const downloadPromise=page.waitForEvent("download");
  await page.getByRole("button", {name:"CSV",exact:true}).click();
  await downloadPromise;
  await page.getByRole("button", {name:"Close report",exact:true}).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await nav("Networks & VLANs");
  await page.getByLabel("Location scope").selectOption(ids.hall1);
  await page.getByLabel("Search records").fill("88");
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page.getByLabel("Location scope").selectOption(ids.hq);
  await expect(page.locator("tbody tr")).toHaveCount(0);
  await page.getByLabel("Location scope").selectOption("");
  await nav("Overview");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(300);
  if (
    await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
  )
    throw Error("Mobile horizontal overflow");
  await shot("mobile-dark");
  await nav("Network map");
  await expect(
    page.getByRole("img", { name: "Network topology graph" }),
  ).toBeVisible();
  if (
    await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
  )
    throw Error("Mobile graph overflow");
  if (errors.length) throw Error(errors.join("\n"));
  console.log(
    "PASS v2: topology and ports, tunnel VLAN 20→30, encrypted email reveal, host/VM, switch template, hall hierarchy, scoped Excel import, dark mode persistence and mobile.",
  );
} finally {
  await context.close();
  await browser.close();
}
