/** Shared browser-test helpers (real API flows; tokens and links are never printed). */
import {
  expect,
  type APIRequestContext,
  type Browser,
  type Page,
} from "@playwright/test";

export const password = process.env.DEMO_PASSWORD || "Local-Demo-Password-449!";

export async function signIn(page: Page, role = "student", locale = "en") {
  await page.goto(`/${locale}/login`);
  await page
    .getByLabel(locale === "en" ? "Email" : "E-Mail", { exact: true })
    .fill(role + "@example.invalid");
  await page
    .getByLabel(locale === "en" ? "Password" : "Passwort", { exact: true })
    .fill(password);
  await page
    .getByRole("button", {
      name: locale === "en" ? "Sign in" : "Anmelden",
      exact: true,
    })
    .click();
  await expect(page).toHaveURL(new RegExp("/" + locale + "$"));
}

/** Path + query of the newest Databrix link Mailpit caught for this address (never printed). */
export async function mailedLink(
  request: APIRequestContext,
  to: string,
  marker: string,
) {
  const mailpit = process.env.MAILPIT_URL || "http://localhost:8025";
  for (let attempt = 0; attempt < 20; attempt++) {
    const found = await request.get(
      `${mailpit}/api/v1/search?query=${encodeURIComponent(`to:"${to}"`)}`,
    );
    for (const m of (await found.json()).messages ?? []) {
      const text: string = (
        await (await request.get(`${mailpit}/api/v1/message/${m.ID}`)).json()
      ).Text;
      const url = text
        .match(/https?:\/\/\S+/g)
        ?.find((u) => u.includes(marker));
      if (url) return new URL(url).pathname + new URL(url).search;
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error("No mail with that link arrived in Mailpit");
}

/** A fresh, verified and accepted student who is in no course yet (via the real API flow). */
export async function freshStudent(
  browser: Browser,
  request: APIRequestContext,
) {
  const email = `e2e.join.${Date.now()}@example.org`;
  const page = await (await browser.newContext()).newPage();
  await page.request.get("/api/v1/session/");
  const csrf = async () =>
    (await page.context().cookies()).find((c) => c.name === "csrftoken")
      ?.value ?? "";
  const post = async (path: string, data: object) =>
    page.request.post(`/api/v1/${path}`, {
      data,
      headers: { "X-CSRFToken": await csrf() },
    });
  await post("session/register/", {
    first_name: "Jo",
    last_name: "Join",
    email,
    password,
    locale: "en",
  });
  const key = new URLSearchParams(
    (await mailedLink(request, email, "verify-email")).split("?")[1],
  ).get("key");
  await post("session/verify/", { key });
  const admin = await (await browser.newContext()).newPage();
  await signIn(admin, "admin");
  await admin.goto("/en/admin");
  await admin.getByRole("button", { name: `Accept: ${email}` }).click();
  await expect(
    admin.getByRole("button", { name: `Accept: ${email}` }),
  ).toHaveCount(0);
  await page.goto("/en/login");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/\/en$/);
  return page;
}

/** Enroll the signed-in student and choose "work alone" through the API (same calls as the page). */
export async function joinAlone(page: Page, course: number) {
  const csrf =
    (await page.context().cookies()).find((c) => c.name === "csrftoken")
      ?.value ?? "";
  for (const path of [
    `courses/${course}/enroll/`,
    `courses/${course}/work-alone/`,
  ])
    expect(
      (
        await page.request.post(`/api/v1/${path}`, {
          data: {},
          headers: { "X-CSRFToken": csrf },
        })
      ).ok(),
    ).toBe(true);
}

/** Lessons are not listed on the course page any more (guided start); open one by title via the outline API. */
export async function openLesson(
  page: Page,
  course: number,
  title: string,
  locale = "en",
) {
  const response = await page.request.get(`/api/v1/courses/${course}/outline/`);
  const outline = (await response.json()) as {
    lessons: { id: number; title: string }[];
  };
  const lesson = outline.lessons.find((l) => l.title === title);
  expect(lesson, `lesson ${title}`).toBeTruthy();
  await page.goto(`/${locale}/courses/${course}/lessons/${lesson!.id}`);
}
