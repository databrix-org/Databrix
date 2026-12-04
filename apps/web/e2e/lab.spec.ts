// Opt-in: needs the local notebook sandbox (deploy/notebook-sandbox) with signed launches, and the demo
// courses' lab URL set to http://localhost:8080/jupyterhub/ (same origin, so the lab can be embedded).
//   LAB_E2E=1 pnpm test:e2e -- lab
import { test, expect } from "@playwright/test";
import { freshStudent } from "./helpers";
test.skip(
  !process.env.LAB_E2E,
  "set LAB_E2E=1 with the notebook sandbox running",
);
test.use({ baseURL: "http://localhost:8080" }); // the embedded Hub is served under this origin
test.setTimeout(240_000);

test("guided start, notebook in the page, hand in from Jupyter, then compare with the solution", async ({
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
  await page.getByRole("button", { name: "Start notebook" }).click();

  const lab = page.frameLocator('iframe[title="Notebook lab"]');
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
  await page.getByRole("button", { name: "Start notebook" }).click();
  await expect(lab.locator(".jp-Notebook").first()).toBeVisible({
    timeout: 60_000,
  });
  await lab.getByRole("button", { name: "Hand in" }).first().click();
  await lab
    .locator(".jp-Dialog")
    .getByRole("button", { name: "Hand in" })
    .click();
  await expect(lab.getByText(/Already submitted/)).toBeVisible({
    timeout: 30_000,
  });
});
