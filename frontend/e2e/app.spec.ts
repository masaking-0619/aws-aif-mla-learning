import { test, expect } from "@playwright/test";

test("seeded API, range practice and core navigation", async ({ page, request }) => {
  const health = await request.get("http://127.0.0.1:8000/api/health");
  expect(health.ok()).toBeTruthy();

  const questions = await request.get("http://127.0.0.1:8000/api/questions/full?limit=1000");
  expect((await questions.json()).length).toBeGreaterThanOrEqual(145);

  const glossary = await request.get("http://127.0.0.1:8000/api/glossary?limit=1000");
  expect((await glossary.json()).length).toBeGreaterThanOrEqual(115);

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "ダッシュボード" })).toBeVisible();

  await page.getByRole("button", { name: "範囲別演習", exact: true }).click();
  await expect(page.getByText("出題分野（複数選択可）")).toBeVisible();
  await page.getByRole("button", { name: "範囲別演習を開始" }).click();
  await expect(page.locator(".quiz")).toBeVisible();

  await page.getByRole("button", { name: "問題バンク", exact: true }).click();
  await expect(page.getByPlaceholder("問題文・分野・解説で検索")).toBeVisible();

  await page.getByRole("button", { name: "用語検索", exact: true }).click();
  await page.getByPlaceholder("用語・説明・分野を検索").fill("教師あり学習");
  await expect(page.getByText("教師あり学習", { exact: true }).first()).toBeVisible();
});
