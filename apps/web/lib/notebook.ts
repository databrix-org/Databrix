import { mutate } from "@repo/api-client";

export type LabStatus =
  "pending" | "intro" | "choose" | "unconfigured" | "ready";
type Launch = { status: LabStatus; url: string | null; token?: string };

/**
 * Opens the notebook lab. With a signed launch the token is POSTed (never put in a URL), so the Hub logs
 * the user in and opens the workspace straight at the exercise notebook.
 * - `frame`: name of an <iframe> on the page (embedded lab); otherwise a new tab is opened.
 * Returns the status so callers can explain why nothing opened.
 */
export async function openNotebookLab(
  courseId: number,
  options: { team?: number; frame?: string } = {},
) {
  // Popup blockers only allow windows opened during the click, so a new tab is opened first.
  const name = options.frame ?? `databrix-lab-${Date.now()}`;
  const tab = options.frame ? null : window.open("about:blank", name);
  if (tab) tab.opener = null;
  try {
    const launch = await mutate<Launch>(
      `courses/${courseId}/notebook/launch/`,
      options.team === undefined ? {} : { team: options.team },
    );
    if (!launch.url) {
      tab?.close();
      return launch.status;
    }
    if (!launch.token) {
      if (options.frame) {
        const frame = document.querySelector<HTMLIFrameElement>(
          `iframe[name="${options.frame}"]`,
        );
        if (frame) frame.src = launch.url;
      } else if (tab) tab.location.href = launch.url;
      else window.open(launch.url, "_blank", "noopener,noreferrer");
      return launch.status;
    }
    const form = document.createElement("form");
    form.method = "POST";
    form.action = launch.url;
    // No rel=noopener here: it would make the browser ignore the named tab (opener is already cut above).
    form.target = options.frame || tab ? name : "_blank";
    form.hidden = true;
    const field = document.createElement("input");
    field.type = "hidden";
    field.name = "token";
    field.value = launch.token;
    form.append(field);
    document.body.append(form);
    form.submit();
    form.remove();
    return launch.status;
  } catch (error) {
    tab?.close();
    throw error;
  }
}
