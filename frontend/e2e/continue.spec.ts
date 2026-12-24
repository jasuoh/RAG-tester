import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { expectNoSidewaysScroll, shot } from "./helpers";

test("an interrupted rehearsal continues where it stopped", async ({ page }) => {
  await page.goto("/");
  await page.getByText("Quick", { exact: true }).click();
  await page.getByRole("button", { name: "Start quick rehearsal" }).click();
  await expect(page.getByText(/about \d+ minutes? left/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "Checking: Edge cases" })).toBeVisible();
  process.kill(Number(readFileSync(process.env.WORKER_PID!, "utf8")), "SIGKILL");

  await expect(page.getByRole("heading", { name: "Interrupted" })).toBeVisible();
  await expect(page.getByText("4 of 5 sections saved")).toBeVisible();
  await expectNoSidewaysScroll(page);
  await shot(page, "interrupted");

  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("heading", { name: "Checking: Edge cases" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Continue" })).toBeHidden();
  await expect(page.getByRole("heading", { name: /^(Ready|Not complete)$/ })).toBeVisible();
});
