import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import {
  freshStudent,
  joinAlone,
  mailedLink,
  openLesson,
  password,
  signIn,
} from "./helpers";
test("public pages, invitation-only sign in, and legal content", async ({
  page,
}) => {
  await page.goto("/en");
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await expect(
    page.getByRole("heading", { name: "Learn. Apply. Collaborate." }),
  ).toBeVisible();
  await page.goto("/en/imprint");
  await expect(
    page.getByText("Votan Enterprise UG", { exact: false }),
  ).toBeVisible();
  await page.goto("/en/login");
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});
test("student learns, changes language, opens teams, and creates a support ticket", async ({
  page,
}) => {
  await signIn(page);
  await page.getByRole("link", { name: "Courses", exact: true }).click();
  await openLesson(page, 1, "Introduction");
  await expect(
    page.getByRole("heading", { name: "Introduction", exact: true }),
  ).toBeVisible();
  if (
    await page
      .getByRole("button", { name: "Completed", exact: true })
      .isVisible()
  )
    await page.getByRole("button", { name: "Completed", exact: true }).click();
  await page.getByRole("button", { name: "Mark complete" }).click();
  await expect(
    page.getByRole("button", { name: "Completed", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("progressbar", { name: "Completed" }),
  ).toHaveAttribute("aria-valuenow", /^[1-9]/);
  await page.getByRole("button", { name: /^Account:/ }).click();
  await page.getByRole("menuitem", { name: "Deutsch", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Introduction", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Abgeschlossen", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: /^Konto:/ }).click();
  await page.getByRole("menuitem", { name: "Support", exact: true }).click();
  const subject = `Browser support test ${Date.now()}`;
  await page.getByLabel("Titel", { exact: true }).fill(subject);
  await page
    .getByLabel("Beschreibung", { exact: true })
    .fill("Please help with my course.");
  await page.getByRole("button", { name: "Speichern", exact: true }).click();
  await expect(
    page.getByRole("button", { name: new RegExp(subject) }),
  ).toBeVisible();
});
test("student uploads a notebook and receives an immutable accepted receipt", async ({
  browser,
  request,
}) => {
  // A fresh student working alone: hand-ins are final, so the shared demo team cannot hand in twice.
  const page = await freshStudent(browser, request);
  await joinAlone(page, 1);
  await openLesson(page, 1, "Notebook exercise");
  await page.getByLabel("Upload files", { exact: true }).setInputFiles({
    name: "browser.ipynb",
    mimeType: "application/json",
    buffer: Buffer.from(
      JSON.stringify({
        nbformat: 4,
        nbformat_minor: 5,
        metadata: {},
        cells: [
          {
            id: "code1",
            cell_type: "code",
            execution_count: 1,
            metadata: {},
            source: ["print(1)"],
            outputs: [{ output_type: "stream", name: "stdout", text: ["1\n"] }],
          },
        ],
      }),
    ),
  });
  await page.getByRole("button", { name: "Submit work", exact: true }).click();
  await expect(page.getByRole("link", { name: /#\d+ · / })).toBeVisible();
  await page.getByRole("link", { name: /#\d+ · / }).click();
  await expect(page.getByText("Accepted", { exact: true }).first()).toBeVisible(
    { timeout: 40000 },
  );
  await page.getByRole("button", { name: "Preview: browser.ipynb" }).click();
  await expect(page.getByText("print(1)", { exact: true })).toBeVisible();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});
test("instructor authors reading content and records a grade with history", async ({
  page,
}) => {
  await signIn(page, "instructor");
  await page.getByRole("link", { name: "Course overview" }).first().click();
  await page.getByRole("link", { name: "Manage", exact: true }).click();
  await expect(page.getByRole("tab", { name: "Learning" })).toBeVisible();
  await page
    .getByRole("button", { name: "Manage", exact: true })
    .first()
    .click();
  await expect(
    page.getByRole("textbox", { name: "Instructions" }),
  ).toBeVisible();
  await page
    .getByRole("textbox", { name: "Instructions" })
    .fill("Updated course instructions from browser test.");
  const image = Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEklEQVR4nGNkYPjPwMDAxAAGAAsfAQMU4wsAAAAAAElFTkSuQmCC",
    "base64",
  );
  const chooser = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "image", exact: true }).click();
  await (
    await chooser
  ).setFiles({
    name: "course-diagram.png",
    mimeType: "image/png",
    buffer: image,
  });
  await expect(page.locator(".ql-editor img")).toHaveAttribute(
    "src",
    /\/api\/v1\/assets\/.*\/inline\//,
    { timeout: 30000 },
  );
  await expect
    .poll(() =>
      page
        .locator(".ql-editor img")
        .evaluate((img) => (img as HTMLImageElement).naturalWidth),
    )
    .toBeGreaterThan(0);
  await page.getByRole("button", { name: "Save", exact: true }).first().click();
  await page
    .getByRole("link", { name: "Submissions", exact: true })
    .first()
    .click();
  await page.getByRole("link", { name: "Preview →" }).first().click();
  await page.getByLabel("Score", { exact: true }).fill("8");
  await page
    .getByLabel("Feedback", { exact: true })
    .fill("Reviewed exact accepted snapshot.");
  await page.getByRole("button", { name: "Grade", exact: true }).click();
  await expect(
    page
      .getByText("Reviewed exact accepted snapshot.", { exact: true })
      .first(),
  ).toBeVisible();
});
test("administrator has invitation and account controls", async ({ page }) => {
  await signIn(page, "admin");
  await page.getByRole("link", { name: "Administration", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Users", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Invite", exact: true }),
  ).toBeVisible();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});
test("responsive sidebar works on a narrow screen", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await signIn(page);
  await page.getByRole("button", { name: "Toggle Sidebar" }).click();
  await page.getByRole("button", { name: /^Account:/ }).click();
  await expect(
    page.getByRole("menuitem", { name: "Support", exact: true }),
  ).toBeVisible();
  await page.getByRole("menuitem", { name: "Support", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Support", exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
});

test("private MP4 supports real browser playback", async ({ page }) => {
  await signIn(page);
  await openLesson(page, 1, "Video lesson");
  const video = page.locator("video");
  await expect(video).toBeVisible();
  await expect
    .poll(() => video.evaluate((v) => (v as HTMLVideoElement).readyState))
    .toBeGreaterThanOrEqual(1);
  await video.evaluate(async (v) => {
    const media = v as HTMLVideoElement;
    media.muted = true;
    await media.play();
  });
  await expect
    .poll(() => video.evaluate((v) => (v as HTMLVideoElement).currentTime))
    .toBeGreaterThan(0.1);
});

test("dashboard groups courses by level and the lobby shows teams and seats", async ({
  page,
}) => {
  await signIn(page);
  await expect(page.getByRole("heading", { name: "My courses" })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Browse courses" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Team lobby" }).first().click();
  await expect(page.getByRole("heading", { name: "Team lobby" })).toBeVisible();
  await expect(page.getByText("Your team")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: /Looking for a team/ }),
  ).toBeVisible();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await page.goto("/en");
  await expect(
    page.getByRole("heading", { name: "Browse courses" }),
  ).toBeVisible();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});
test("self-registration: pending card, emailed link, prefilled sign-in, admin decision", async ({
  browser,
  request,
}) => {
  const email = `e2e.${Date.now()}@example.org`;
  const page = await (await browser.newContext()).newPage();
  await page.goto("/en/login");
  await page.getByRole("link", { name: "No account yet? Register" }).click();
  await page.getByLabel("First name").fill("Nora");
  await page.getByLabel("Last name").fill("Neu");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await page.getByRole("button", { name: "Register" }).click();
  await expect(page.getByText("Registration received")).toBeVisible();
  await expect(page.getByText("Pending acceptance")).toBeVisible();

  // Registered from /en: the emailed link must open the English page by itself.
  const link = await mailedLink(request, email, "verify-email");
  expect(link.startsWith("/en/account/verify-email")).toBe(true);
  await page.goto(link);
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByText("Email confirmed.")).toBeVisible();
  await expect(page.getByText("Pending acceptance")).toBeVisible();
  await expect(page.getByLabel("Email", { exact: true })).toHaveValue(email);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(
    page.getByText("An administrator still has to accept").last(),
  ).toBeVisible();

  const admin = await (await browser.newContext()).newPage();
  await signIn(admin, "admin");
  await admin.goto("/en/admin");
  await expect(
    admin.getByRole("button", { name: `Accept: ${email}` }),
  ).toBeVisible();
  admin.once("dialog", (d) => d.accept());
  await admin.getByRole("button", { name: `Reject: ${email}` }).click();
  await expect(admin.getByText(email)).toHaveCount(0);
});
test("an instructor the administrator authorised is notified and decides registrations", async ({
  browser,
  request,
}) => {
  const admin = await (await browser.newContext()).newPage();
  await signIn(admin, "admin");
  await admin.goto("/en/admin");
  const permission = admin
    .getByRole("row", { name: /instructor@example\.invalid/ })
    .getByRole("checkbox", { name: "May review registrations" });
  if (!(await permission.isChecked())) await permission.click();
  await expect(permission).toBeChecked();

  const email = `e2e.review.${Date.now()}@example.org`;
  const student = await (await browser.newContext()).newPage();
  await student.goto("/en/account/register");
  await student.getByLabel("First name").fill("Rita");
  await student.getByLabel("Last name").fill("Review");
  await student.getByLabel("Email", { exact: true }).fill(email);
  await student.getByLabel("Password", { exact: true }).fill(password);
  await student.getByRole("button", { name: "Register" }).click();
  await expect(student.getByText("Pending acceptance")).toBeVisible();
  // The instructor's notice names the student and links to the review page.
  await mailedLink(request, "instructor@example.invalid", "/registrations");

  const instructor = await (await browser.newContext()).newPage();
  await signIn(instructor, "instructor");
  await instructor
    .getByRole("link", { name: /^(Registrations|Registrierungen)$/ })
    .click();
  await expect(instructor.getByText(email)).toBeVisible();
  await expect(instructor.getByText("admin@example.invalid")).toHaveCount(0);
  expect(
    (await new AxeBuilder({ page: instructor }).analyze()).violations,
  ).toEqual([]);
  instructor.once("dialog", (d) => d.accept());
  await instructor
    .getByRole("button", { name: new RegExp(`^(Reject|Ablehnen): ${email}`) })
    .click();
  await expect(instructor.getByText(email)).toHaveCount(0);

  await permission.click(); // leave the demo instructor as it was
  await expect(permission).not.toBeChecked();
});
test("a new student joins a course without a key and then sees its lessons", async ({
  browser,
  request,
}) => {
  const page = await freshStudent(browser, request);
  await page.goto("/en/courses/2");
  await expect(
    page.getByRole("heading", { name: "Join course" }),
  ).toBeVisible();
  await expect(page.getByLabel("Enrollment key")).toHaveCount(0);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await page.getByRole("button", { name: "Join course" }).click();
  await expect(page.getByRole("heading", { name: "Join course" })).toHaveCount(
    0,
  );
  // Guided start: intro video first, then alone or team, then the lab (no instructor confirmation).
  await expect(
    page.getByRole("heading", { name: "Your next steps" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Work alone" })).toHaveCount(0);
  await page.locator("video").evaluate(async (v: HTMLVideoElement) => {
    v.muted = true;
    await v.play();
  });
  await page.getByRole("button", { name: "Work alone" }).click();
  await expect(page.getByText("Your choice")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Start notebook" }),
  ).toBeEnabled();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});
