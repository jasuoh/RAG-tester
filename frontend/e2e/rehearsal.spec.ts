import { expect, test } from "@playwright/test";
import { expectNoSidewaysScroll, shot } from "./helpers";

test("a correct project goes from start to ready", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(page.getByText(/^Last commit/)).toBeVisible();
  await expectNoSidewaysScroll(page);
  await shot(page, "start");
  await page.getByText("Quick", { exact: true }).click();
  await page.getByText("Seed", { exact: true }).click();
  await page.getByRole("textbox", { name: "Seed" }).fill("8841");
  await page.getByRole("button", { name: "Start quick rehearsal" }).click();

  await expect(page.getByRole("heading", { name: "Checking: Setup" })).toBeVisible();
  await expect(page.getByText("README covers all topics")).toBeVisible();
  await shot(page, "live");
  await expectNoSidewaysScroll(page);
  // Still running, so the lines above saw the live page and not the report.
  await expect(page.getByRole("button", { name: "Stop" })).toBeVisible({ timeout: 1 });

  await expect(page.getByRole("heading", { name: "Ready", exact: true })).toBeVisible();
  await expect(page.getByText("seed 8841")).toBeVisible();
  await expectNoSidewaysScroll(page);
  await shot(page, "ready");

  await page.goBack();
  await page.reload();
  await expect(page.getByRole("link", { name: /^Ready/ })).toBeVisible();
  expect(errors).toEqual([]);
});
