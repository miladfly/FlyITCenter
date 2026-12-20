// UI checks for 2.6.0. Needs the synthetic fixture from seed_v2_browser.py served on TEST_URL.
import { chromium, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
const base = process.env.TEST_URL || "http://127.0.0.1:3001";
const data = process.env.FIXTURE_DIR || "/tmp/fly-v2-browser";
const ids = JSON.parse(await readFile(data + "/fixture.json", "utf8"));
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/usr/bin/chromium",
  headless: true,
  args: ["--no-sandbox"],
});
const ADMIN = "Synthetic-Test-Password-123";
const errors = [];
async function session(lang, width = 1440) {
  const context = await browser.newContext({ viewport: { width, height: 950 } });
  await context.addInitScript((l) => localStorage.setItem("rooja-lang", l), lang);
  const page = await context.newPage();
  page.setDefaultTimeout(6000);
  page.on("pageerror", (e) => errors.push(e.message));
  return { context, page };
}
async function login(page, username, password) {
  await page.goto(base);
  await page.locator("[name=username]").fill(username);
  await page.locator("[name=password]").fill(password);
  await page.locator(".auth-box form .primary").click();
  await page.locator(".stats-grid").waitFor();
}
const nav = async (page, text) => {
  if (await page.locator(".mobile-toggle").isVisible()) await page.locator(".mobile-toggle").click();
  await page.locator(".sidebar nav button").filter({ hasText: text }).click();
};
try {
  const { context, page } = await session("fa");
  await login(page, "demo-admin", ADMIN);
  await page.getByLabel("Company", { exact: true }).selectOption(ids.company);

  // Sidebar shows the chosen company and opens the company list.
  await expect(page.locator(".workspace-chip")).toContainText("Enzo");
  await page.locator(".workspace-chip").click();
  await expect(page.locator(".breadcrumb b")).toHaveText("شرکت‌ها");

  // Renewal dates are shown in the Persian calendar; the ISO date stays in the tooltip.
  await nav(page, "تمدید سرویس‌ها");
  await expect(page.locator("td span[title]").first()).toHaveText(/[۰-۹]+ [آ-ی]+ ۱۴[۰-۹]{2}/);
  // Import button only where it applies.
  await expect(page.locator(".header-buttons").getByText("ورود از اکسل")).toHaveCount(0);
  await nav(page, "کلاینت‌ها");
  await expect(page.locator(".header-buttons").getByText("ورود از اکسل")).toHaveCount(1);
  await nav(page, "کاربران و نقش‌ها");
  await expect(page.locator(".header-buttons").getByText("ورود از اکسل")).toHaveCount(0);

  // Persian text is never letter-spaced (it would break joined letters).
  const spaced = await page.evaluate(() =>
    [...document.querySelectorAll("body *")].filter(
      (e) => /[\u0600-\u06ff]/.test(e.textContent || "") && !e.closest(".logo") &&
        !["normal", "0px"].includes(getComputedStyle(e).letterSpacing),
    ).length,
  );
  expect(spaced).toBe(0);

  // Reset another user's password from the users table.
  const me = await (await page.request.get(base + "/api/me")).json();
  const username = "ui-user-" + Date.now();
  const created = await page.request.post(base + "/api/users", {
    headers: { "x-csrf-token": me.csrf },
    data: { username, name: "UI Tester", password: "First-Password-123", role_id: "viewer", companies: [ids.company] },
  });
  expect(created.ok()).toBeTruthy();
  await page.reload();
  await nav(page, "کاربران و نقش‌ها");
  const row = page.locator("tr").filter({ hasText: username });
  await row.getByRole("button", { name: "تعیین رمز جدید" }).click();
  await page.locator(".modal [name=password]").fill("Reset-Password-123");
  await page.locator(".modal [name=repeat]").fill("Different-Pass-123");
  await page.locator(".modal button.primary").click();
  await expect(page.locator(".modal .error")).toContainText("یکسان نیست");
  await page.locator(".modal [name=repeat]").fill("Reset-Password-123");
  await page.locator(".modal button.primary").click();
  await expect(page.locator(".modal")).toHaveCount(0);

  // The user signs in with the new password and changes it again from the account dialog.
  const other = await session("en");
  await login(other.page, username, "Reset-Password-123");
  await other.page.locator(".profile").click();
  await other.page.locator("[name=currentPassword]").fill("wrong-password-1");
  await other.page.locator("[name=newPassword]").fill("Changed-Password-123");
  await other.page.locator(".modal [name=repeat]").fill("Changed-Password-123");
  await other.page.getByRole("button", { name: "Save new password" }).click();
  await expect(other.page.locator(".modal .error")).toContainText("Current password is incorrect");
  await other.page.locator("[name=currentPassword]").fill("Reset-Password-123");
  await other.page.getByRole("button", { name: "Save new password" }).click();
  await expect(other.page.locator("[name=currentPassword]")).toHaveValue("");
  await other.context.close();
  const check = await session("en");
  await login(check.page, username, "Changed-Password-123");
  await check.context.close();

  // Activity log: readable labels and search.
  await nav(page, "گزارش فعالیت‌ها");
  await expect(page.locator(".audit-list")).toContainText("تعیین رمز جدید برای کاربر");
  await expect(page.locator(".audit-list")).not.toContainText("record.save");
  await page.getByLabel("جست‌وجو در رویدادها").fill(username);
  await expect(page.locator(".audit-row").first()).toContainText(username);

  // Backup page: one clear flow, styled file picker.
  await nav(page, "پشتیبان‌گیری و بازیابی");
  await expect(page.locator(".backup-step")).toBeVisible();
  await expect(page.locator(".file-drop")).toContainText("انتخاب فایل پشتیبان");
  await context.close();

  // Mobile: no page scrolls sideways.
  const mobile = await session("fa", 390);
  await login(mobile.page, "demo-admin", ADMIN);
  await mobile.page.getByLabel("Company", { exact: true }).selectOption(ids.company);
  for (const label of ["کلاینت‌ها", "تمدید سرویس‌ها", "پشتیبان‌گیری و بازیابی", "گزارش فعالیت‌ها"]) {
    await nav(mobile.page, label);
    const overflow = await mobile.page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
    if (overflow) throw Error("Mobile overflow on " + label);
  }
  await mobile.context.close();
  if (errors.length) throw Error(errors.join("\n"));
  console.log("PASS 2.6: company switcher, Persian dates, import button scope, Persian letter joining, password reset and change, activity log, backup layout and mobile.");
} finally {
  await browser.close();
}
