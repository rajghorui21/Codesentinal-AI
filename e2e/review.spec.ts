import { test, expect } from "@playwright/test";
test("local Python review", async ({ page }) => {
  await page.route("https://fonts.googleapis.com/**", (r) => r.abort());
  await page.goto("/");
  await expect(page.getByText("System operational")).toBeVisible();
  if (process.env.TEST_LOCAL_DOCKER === "1")
    await page.screenshot({
      path: "docs/screenshots/dashboard.png",
      fullPage: true,
    });
  await page.waitForTimeout(2000);
  await page.getByRole("button", { name: "New review" }).click();
  await page.waitForTimeout(2200);
  const completed = page.waitForResponse(
    (r) => r.url().endsWith("/api/reviews") && r.request().method() === "POST",
    { timeout: 70000 },
  );
  await page.getByRole("button", { name: "Start review" }).click();
  const response = await completed;
  expect(response.ok()).toBeTruthy();
  const review = await response.json();
  expect(review.incomplete).toEqual([]);
  expect(review.engines).toContain("Bandit");
  await expect(page.getByText("Potential division by zero")).toBeVisible({
    timeout: 70000,
  });
  await expect(page.getByRole("dialog")).toContainText(
    "Bandit + Python AST + Ruff + Tree-sitter",
  );
  await expect(page.getByRole("dialog")).not.toContainText("unavailable");
  if (process.env.TEST_LOCAL_DOCKER === "1")
    await page.screenshot({ path: "docs/screenshots/review.png" });
  await page.getByRole("button", { name: "Yes", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Yes", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await page.waitForTimeout(3000);
  await page.getByLabel("Close review").click();
  await page.getByRole("button", { name: "Suggestions", exact: true }).click();
  await page.getByLabel("Severity").selectOption("Medium");
  await expect(
    page.getByText("Potential division by zero").first(),
  ).toBeVisible();
  await page.waitForTimeout(2000);
  await page.getByRole("button", { name: "Reports", exact: true }).click();
  const download = page.waitForEvent("download");
  await page.getByText("Download report").click();
  expect((await download).suggestedFilename()).toContain(".md");
  await page.waitForTimeout(1600);
});
