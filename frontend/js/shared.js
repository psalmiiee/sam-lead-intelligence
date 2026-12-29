function showToast(message, type = "info") {
  let toast = document.getElementById("toast");
  if (!toast) {
    toast = document.createElement("div");
    toast.id = "toast";
    toast.className = "toast";
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.dataset.type = type;
  toast.classList.add("visible");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => toast.classList.remove("visible"), type === "error" ? 4000 : 2600);
}

function showLoading(btn, originalText) {
  if (!btn) return;
  btn.disabled = true;
  btn.dataset.originalText = originalText || btn.textContent;
  btn.textContent = "Loading…";
  btn.classList.add("loading");
}

function hideLoading(btn) {
  if (!btn) return;
  btn.disabled = false;
  btn.textContent = btn.dataset.originalText || "Done";
  btn.classList.remove("loading");
}

function scoreTierClass(tier) {
  if (!tier) return "";
  return `tier-${tier.toLowerCase()}`;
}

function statusBadgeClass(status) {
  return `status-${(status || "").toLowerCase().replace(/\s+/g, "-")}`;
}

// Some older leads stored tool diagnostics alongside real findings. A line
// like that is not a finding about the prospect, so nothing prospect-facing
// may quote it. Matched generously on purpose: a false positive only hides a
// note we could not trust anyway.
const TOOL_NOTE_PREFIXES = [
  "could not be measured",
  "could not be checked",
  "could not be verified",
  "could not be determined",
  "no longer reports this audit",
  "not checked",
  "not yet checked",
  "tool note",
  "diagnostic",
];

function isToolNote(text) {
  if (text === null || text === undefined) return false;
  const s = String(text).trim().toLowerCase();
  if (!s) return false;
  return TOOL_NOTE_PREFIXES.some((p) => s.includes(p));
}

function realIssues(issues) {
  if (!Array.isArray(issues)) return [];
  return issues.filter((i) => typeof i === "string" && i.trim() && !isToolNote(i));
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
