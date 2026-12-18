import { ClipboardCheck, FlaskConical, FolderKanban } from "lucide-react";
import { api } from "./api.js";

export const KIND = {
  assignment: { label: "Assignment", icon: ClipboardCheck, tone: "brand" },
  lab: { label: "Lab record", icon: FlaskConical, tone: "teal" },
  project: { label: "Project", icon: FolderKanban, tone: "amber" },
};

export function fmtDate(iso) {
  if (!iso) return "No due date";
  return new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export const isPastDue = (a) => Boolean(a.due_at) && new Date(a.due_at) < new Date();

// Opens an uploaded file through a short-lived signed link. The tab is opened
// before the await so popup blockers treat it as part of the click.
export async function openFile(fileId) {
  const tab = window.open("", "_blank");
  try {
    const r = await api.fileDownloadUrl(fileId);
    if (tab) tab.location.href = `/api${r.download_url}`;
    else window.location.assign(`/api${r.download_url}`);
  } catch (e) {
    tab?.close();
    alert(e.message || "Could not open the file");
  }
}
