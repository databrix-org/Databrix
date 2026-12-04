// Opt-in: needs the Shibboleth SP (compose profile "sso") and the test IdP (deploy/sso-sandbox).
//   SSO_E2E=1 pnpm test:e2e -- sso
import { test, expect } from "@playwright/test";
test.skip(!process.env.SSO_E2E, "set SSO_E2E=1 with the SSO sandbox running");
const origin = "http://localhost:8080"; // must equal PUBLIC_ORIGIN: the SSO callback returns there

async function shibbolethLogin(
  page: import("@playwright/test").Page,
  user: string,
) {
  await page.goto(`${origin}/en/login`);
  await page
    .getByRole("button", { name: "Institutional sign in" })
    .first()
    .click();
  await page.waitForURL(/localhost:8445/);
  await page
    .getByLabel(/Username|email/i)
    .first()
    .fill(user);
  await page.getByLabel("Password", { exact: true }).fill("dhbw-test-password");
  await page.getByRole("button", { name: /Sign In/i }).click();
}

test("lehre account signs in via Shibboleth and lands on the dashboard", async ({
  page,
}) => {
  await shibbolethLogin(page, "lea.student@lehre.dhbw-stuttgart.de");
  await expect(
    page.getByRole("heading", { name: /Dashboard · Lea/ }),
  ).toBeVisible();
});

test("accounts outside lehre.dhbw-stuttgart.de are refused", async ({
  page,
}) => {
  await shibbolethLogin(page, "eva.extern@example.org");
  await expect(
    page.getByText("Only @lehre.dhbw-stuttgart.de accounts can sign in here"),
  ).toBeVisible();
});
