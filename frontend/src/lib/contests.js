// Shared helpers for coding contests (student page and staff studio).

export const PHASE = {
  running: { label: "Live", tone: "teal" },
  upcoming: { label: "Upcoming", tone: "amber" },
  ended: { label: "Ended", tone: "slate" },
};

export const VERDICT = {
  accepted: { label: "Accepted", tone: "teal" },
  partial: { label: "Partial", tone: "amber" },
  wrong: { label: "Wrong answer", tone: "rose" },
};

export function fmtWhen(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString(undefined, {
    day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
  });
}

// "2d 4h", "3h 12m", "45m", "30s"
export function fmtLeft(ms) {
  if (ms <= 0) return "0s";
  const s = Math.floor(ms / 1000);
  const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60);
  if (d) return `${d}d ${h}h`;
  if (h) return `${h}h ${m}m`;
  if (m) return `${m}m`;
  return `${s}s`;
}

// Value for <input type="datetime-local"> from a Date.
export function toLocalInput(d) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export const LANG_STARTERS = {
  python: "import sys\n\n# Read input with input()/sys.stdin; print your answer.\n",
  javascript: "const lines = require('fs').readFileSync(0, 'utf8').split('\\n');\n",
  cpp: "#include <bits/stdc++.h>\nusing namespace std;\n\nint main() {\n    return 0;\n}\n",
  java: "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner sc = new Scanner(System.in);\n    }\n}\n",
  c: "#include <stdio.h>\n\nint main() {\n    return 0;\n}\n",
};
