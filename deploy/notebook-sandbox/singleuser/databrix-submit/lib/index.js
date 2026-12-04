// "Abgeben" in the notebook toolbar: saves the notebook, then the workspace server hands it in to Databrix.
// Handing in is final (the model solution opens afterwards), so the student confirms first.
import { Dialog, ToolbarButton, showDialog } from "@jupyterlab/apputils";
import { ServerConnection } from "@jupyterlab/services";
import { Widget } from "@lumino/widgets";

const de = (navigator.language || "").toLowerCase().startsWith("de");
const T = de
  ? {
      submit: "Abgeben",
      tooltip: "Notebook bei Databrix abgeben",
      confirmTitle: "Notebook abgeben?",
      confirm:
        "Die Abgabe ist endgültig. Danach siehst du die Musterlösung und kannst deine Lösung damit vergleichen.",
      sending: "Wird abgegeben …",
      doneTitle: "Abgegeben",
      done: "Deine Abgabe ist eingegangen.",
      compare: "Mit Musterlösung vergleichen",
      failedTitle: "Abgabe nicht möglich",
      retry: "Bitte später erneut versuchen.",
      cancel: "Abbrechen",
      close: "Schließen",
    }
  : {
      submit: "Hand in",
      tooltip: "Hand this notebook in to Databrix",
      confirmTitle: "Hand in this notebook?",
      confirm:
        "Handing in is final. Afterwards you can compare your notebook with the model solution.",
      sending: "Handing in …",
      doneTitle: "Handed in",
      done: "Your submission has arrived.",
      compare: "Compare with the model solution",
      failedTitle: "Could not hand in",
      retry: "Please try again later.",
      cancel: "Cancel",
      close: "Close",
    };

function message(text, link) {
  const body = new Widget();
  const p = document.createElement("p");
  p.textContent = text;
  body.node.append(p);
  if (link) {
    const a = document.createElement("a");
    a.href = link;
    a.target = "_blank"; // Databrix opens next to the lab; the notebook tab stays open
    a.rel = "noopener noreferrer";
    a.textContent = T.compare;
    a.style.cssText = "display:inline-block;margin-top:12px;font-weight:600;text-decoration:underline";
    body.node.append(a);
  }
  return body;
}

async function handIn(panel, button) {
  const ok = await showDialog({
    title: T.confirmTitle,
    body: T.confirm,
    buttons: [Dialog.cancelButton({ label: T.cancel }), Dialog.okButton({ label: T.submit })],
  });
  if (!ok.button.accept) return;
  button.enabled = false;
  try {
    await panel.context.save();
    const settings = ServerConnection.makeSettings();
    const response = await ServerConnection.makeRequest(
      settings.baseUrl + "databrix/submit",
      { method: "POST", body: JSON.stringify({ path: panel.context.path }) },
      settings,
    );
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      await showDialog({
        title: T.failedTitle,
        body: data.detail || data.message || T.retry,
        buttons: [Dialog.okButton({ label: T.close })],
      });
      return;
    }
    await showDialog({
      title: T.doneTitle,
      body: message(T.done, data.url),
      buttons: [Dialog.okButton({ label: T.close })],
    });
  } finally {
    button.enabled = true;
  }
}

// Students see the notebook only: no sidebars or activity bars, and a clearly visible "Abgeben" button.
const STYLE = `
  #jp-left-stack, #jp-right-stack, .jp-SideBar.lm-TabBar { display: none !important; }
  jp-button.databrix-submit::part(control) {
    background: #2563eb; color: #fff; border-radius: 6px; padding: 0 16px; font-weight: 600;
  }
  jp-button.databrix-submit:hover::part(control) { background: #1d4ed8; }
  jp-button.databrix-submit .jp-ToolbarButtonComponent-label { color: #fff; }
`;

const plugin = {
  id: "databrix-submit:toolbar",
  description: "Hand notebooks in to Databrix",
  autoStart: true,
  activate: (app) => {
    const style = document.createElement("style");
    style.textContent = STYLE;
    document.head.append(style);
    void app.restored.then(() => {
      app.shell.collapseLeft?.();
      app.shell.collapseRight?.();
    });
    app.docRegistry.addWidgetExtension("Notebook", {
      createNew: (panel) => {
        const button = new ToolbarButton({
          label: T.submit,
          tooltip: T.tooltip,
          className: "databrix-submit",
          onClick: () => void handIn(panel, button),
        });
        // Rightmost in the toolbar, where students look for the action that finishes their work.
        panel.toolbar.addItem("databrixSubmit", button);
        return button;
      },
    });
  },
};

export default plugin;
