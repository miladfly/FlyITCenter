import { chromium, expect } from "@playwright/test";
import { readFile, mkdir } from "node:fs/promises";
const base = process.env.TEST_URL || "http://127.0.0.1:3001";
const browser = await chromium.launch({
  executablePath: "/usr/bin/chromium",
  headless: true,
  args: ["--no-sandbox"],
});
const context = await browser.newContext({
  viewport: { width: 1440, height: 1100 },
});
const page = await context.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
await page.goto(base);
await page.locator(".auth-box").waitFor();
const needsSetup = await page.locator("[name=token]").count();
if (needsSetup) {
  await page
    .locator("[name=token]")
    .fill(
      (await readFile("/tmp/rooja-browser-data/bootstrap.txt", "utf8")).trim(),
    );
  await page.locator("[name=name]").fill("مدیر روجا");
}
await page.locator("[name=username]").fill("browser-admin");
await page.locator("[name=password]").fill("Browser-Test-Password-123");
await page
  .locator(".auth-box button[type=submit], .auth-box form .primary")
  .click();
await page.locator(".stats-grid").waitFor();
await expect(page.locator(".stat-value").nth(1)).toContainText("۲۱");
await mkdir("/workspace/rooja-it/screenshots", { recursive: true });
await page.screenshot({
  path: "/workspace/rooja-it/screenshots/dashboard-fa.png",
  fullPage: true,
});
await page
  .locator(".sidebar nav button")
  .filter({ hasText: "کلاینت‌ها" })
  .click();
await page.getByLabel("Search records").fill("قاسمی");
await expect(page.locator("tbody tr")).toHaveCount(1);
await expect(page.locator("tbody")).toContainText("172.16.20.11");
await page
  .locator(".sidebar nav button")
  .filter({ hasText: "تجهیزات و توپولوژی" })
  .click();
await page
  .locator(".device-tabs button")
  .filter({ hasText: "Rooja-SW-Core" })
  .click();
await page.locator(".port").filter({ hasText: /^48$/ }).click();
await expect(page.locator(".port-details")).toContainText("Gig1_Sophos");
await page.screenshot({
  path: "/workspace/rooja-it/screenshots/topology-fa.png",
  fullPage: true,
});
await page.locator(".topbar .language").click();
await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
await page
  .locator(".sidebar nav button")
  .filter({ hasText: "Overview" })
  .click();
await expect(page.locator("h1")).toContainText("Everything, under control.");
await page.screenshot({
  path: "/workspace/rooja-it/screenshots/dashboard-en.png",
  fullPage: true,
});
await page
  .locator(".sidebar nav button")
  .filter({ hasText: "Networks & VLANs" })
  .click();
await page.getByRole("button", { name: "Add VLAN", exact: true }).click();
await page.locator(".modal [name=name]").fill("Browser test VLAN");
await page.locator("[name=vid]").fill("222");
await page.locator("[name=subnet]").fill("10.222.0.0/24");
await page.getByRole("button", { name: "Save record" }).click();
await expect(page.getByRole("dialog")).toHaveCount(0);
await page.getByLabel("Search records").fill("Browser test VLAN");
await expect(page.locator("tbody tr")).toHaveCount(1);
await page.reload();
await page
  .locator(".sidebar nav button")
  .filter({ hasText: "Networks & VLANs" })
  .click();
await page.getByLabel("Search records").fill("Browser test VLAN");
await expect(page.locator("tbody tr")).toHaveCount(1);
await page.locator("tbody .danger").click();
await page.getByRole("button", { name: "Confirm deletion" }).click();
await expect(page.locator("tbody tr")).toHaveCount(0);
await page
  .locator(".sidebar nav button")
  .filter({ hasText: "Overview" })
  .click();
await page.setViewportSize({ width: 390, height: 844 });
await page.waitForTimeout(350);
await page.screenshot({
  path: "/workspace/rooja-it/screenshots/mobile-en.png",
  fullPage: true,
});
const overflow = await page.evaluate(
  () => document.documentElement.scrollWidth > innerWidth,
);
if (overflow) throw Error("Horizontal page overflow on mobile");
await page.locator(".mobile-toggle").click();
await page
  .locator(".sidebar nav button")
  .filter({ hasText: "Password vault" })
  .click();
await expect(page.locator(".vault-banner")).toBeVisible();
await expect(page.locator("tbody tr")).toHaveCount(32);
await page.locator("tbody .icon-btn").first().click();
await expect(page.locator("[name=password]")).toBeVisible();
await page.locator("[name=password]").fill("wrong-password");
await page.getByRole("button", { name: "Reveal for 20 seconds" }).click();
await expect(page.locator(".error")).toContainText(
  "Confirm your account password",
);
await context.close();
await browser.close();
if (errors.length) throw Error(errors.join("\n"));
console.log(
  "PASS: setup/login, Persian & English, search, port 48, persistent CRUD, mobile layout, vault reauthentication; no browser exceptions.",
);
