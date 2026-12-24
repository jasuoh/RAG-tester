import { expect, test } from "@playwright/test";
import { expectNoSidewaysScroll, shot } from "./helpers";

test("a broken project shows what to fix", async ({ page }) => {
  await page.goto("/");
  await page.getByText("Quick", { exact: true }).click();
  await page.getByRole("button", { name: "Start quick rehearsal" }).click();
  await expect(page.getByRole("heading", { name: "Not ready yet" })).toBeVisible();
  await expect(page.getByText("1 thing to fix before your defense")).toBeVisible();
  await expect(page.getByText("debug is missing")).toBeVisible();
  await expectNoSidewaysScroll(page);
  await shot(page, "failure");

  await page.getByRole("button", { name: /^Show \d+ more checks?$/ }).click();
  await page.getByRole("button", { name: /make lint finds no problem/ }).click();
  await expect(page.getByLabel("Output")).toContainText("Success");
  await expect(page.getByText("make lint", { exact: true })).toBeVisible();
});
