// Opt-in: needs the local notebook sandbox (deploy/notebook-sandbox) with signed launches, and the demo
// courses' lab URL set to https://jupyter.localhost:8443/jupyterhub/ (own origin, opened in a new tab).
//   LAB_E2E=1 pnpm test:e2e -- lab
import { test, expect } from "@playwright/test";
import { freshStudent } from "./helpers";
test.skip(
  !process.env.LAB_E2E,
  "set LAB_E2E=1 with the notebook sandbox running",
);
// The sandbox Hub uses a self-signed certificate.
test.use({ baseURL: "http://localhost:8080", ignoreHTTPSErrors: true });
test.setTimeout(240_000);

test("guided start, notebook in a new tab, hand in from Jupyter, then compare with the solution", async ({
  browser,
  request,
}) => {
  const page = await freshStudent(browser, request);
  await page.goto("/en/courses/1");
  await page.getByRole("button", { name: "Join course" }).click();
  await expect(page.getByRole("button", { name: "Work alone" })).toHaveCount(0);
  await page.locator("video").evaluate(async (v: HTMLVideoElement) => {
    v.muted = true;
    await v.play();
  });
  await page.getByRole("button", { name: "Work alone" }).click();
  const [lab] = await Promise.all([
    page.context().waitForEvent("page"),
    page.getByRole("button", { name: "Open notebook" }).click(),
  ]);
  await expect(lab.locator(".jp-Notebook").first()).toBeVisible({
    timeout: 150_000,
  });
  // Only the current exercise's notebook/data files; no lesson folders, videos or images.
  const files = await lab.locator(".jp-DirListing-itemName").allTextContents();
  expect(files.length).toBeGreaterThan(0);
  expect(
    files.every((f) => /\.(ipynb|py|csv|json|txt|xlsx|parquet)$/i.test(f)),
  ).toBe(true);

  await lab.getByRole("button", { name: "Hand in" }).first().click();
  await lab
    .locator(".jp-Dialog")
    .getByRole("button", { name: "Hand in" })
    .click();
  const done = lab.locator(".jp-Dialog");
  await expect(done.getByText("Your submission has arrived.")).toBeVisible({
    timeout: 60_000,
  });
  const href = await done
    .getByRole("link", { name: "Compare with the model solution" })
    .getAttribute("href");
  await page.goto(new URL(href!).pathname);
  await page
    .getByRole("button", { name: "Compare with model solution" })
    .click({ timeout: 60_000 });
  await expect(page.getByText("Model solution", { exact: true })).toBeVisible();

  // Final: a second hand-in is refused with an explanation.
  await page.goto("/en/courses/1");
  await lab.close();
  const [again] = await Promise.all([
    page.context().waitForEvent("page"),
    page.getByRole("button", { name: "Open notebook" }).click(),
  ]);
  await expect(again.locator(".jp-Notebook").first()).toBeVisible({
    timeout: 60_000,
  });
  await again.getByRole("button", { name: "Hand in" }).first().click();
  await again
    .locator(".jp-Dialog")
    .getByRole("button", { name: "Hand in" })
    .click();
  await expect(again.getByText(/Already submitted/)).toBeVisible({
    timeout: 30_000,
  });
});
