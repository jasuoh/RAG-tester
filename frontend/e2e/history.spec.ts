import { expect, type Page, test } from "@playwright/test";
import { expectNoSidewaysScroll, shot } from "./helpers";

async function runSetup(page: Page) {
  await page.goto("/");
  await page.getByText("What we check").click();
  await page.getByRole("button", { name: "Choose none" }).click();
  await page.getByRole("checkbox", { name: "Setup" }).check();
  await page.getByRole("button", { name: /^Start/ }).click();
  await expect(page.getByRole("heading", { name: "Not complete", exact: true })).toBeVisible();
}

test("missing files are added and two runs compared", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Not all found")).toBeVisible();
  const input = page.getByLabel(/Add files from 42/);
  const dataset = { rag_questions: [{ question_id: "a", question: "What is it?" }] };
  await input.setInputFiles([
    { name: "dataset_docs_public.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(dataset)) },
    { name: "moulinette", mimeType: "application/octet-stream", buffer: Buffer.from("x") },
    { name: "cat.png", mimeType: "image/png", buffer: Buffer.from("x") },
  ]);
  await expect(page.getByText(/cat.png: This is not a file from 42/)).toBeVisible();
  await expect(page.getByText("Not found, we calculate recall")).toBeHidden();
  await expectNoSidewaysScroll(page);
  await shot(page, "upload");

  await runSetup(page);
  await runSetup(page);
  await page.goto("/history");
  await page.getByRole("checkbox").first().check();
  await page.getByRole("checkbox").last().check();
  await expectNoSidewaysScroll(page);
  await page.getByRole("link", { name: "Compare" }).click();
  await expect(page.getByText("Nothing got worse.")).toBeVisible();
  await expectNoSidewaysScroll(page);
});
