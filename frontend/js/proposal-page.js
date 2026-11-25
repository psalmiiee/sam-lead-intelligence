/**
 * Proposal page: fills the template from a real lead and your Config, then
 * lets you edit it as a normal document and print it to PDF.
 *
 * The template and its safety rules live in proposal-template.js. What this
 * file adds is the wiring: refuse leads that aren't eligible, keep a live
 * count of placeholders you haven't filled in, and ask before printing a
 * document that still has "[Your Name]" in it.
 */

const params = new URLSearchParams(window.location.search);
const leadId = params.get("id");

const els = {
  loading: document.getElementById("proposalLoading"),
  error: document.getElementById("proposalError"),
  blocked: document.getElementById("proposalBlocked"),
  blockedTitle: document.getElementById("blockedTitle"),
  blockedReason: document.getElementById("blockedReason"),
  blockedBack: document.getElementById("blockedBack"),
  wrap: document.getElementById("proposalWrap"),
  backToLead: document.getElementById("backToLead"),
  status: document.getElementById("placeholderStatus"),
  printBtn: document.getElementById("printBtn"),
  page: document.getElementById("proposalPage"),
};

function showOnly(name) {
  const panels = { loading: els.loading, error: els.error, blocked: els.blocked, wrap: els.wrap };
  Object.entries(panels).forEach(([key, el]) => el.classList.toggle("hidden", key !== name));
}

function showError(message) {
  els.error.textContent = message;
  showOnly("error");
}

function updatePlaceholderStatus() {
  const count = countPlaceholders(els.page.textContent);
  els.status.textContent =
    count === 0 ? "All placeholders filled in" : `${count} placeholder${count === 1 ? "" : "s"} still to fill in`;
  els.status.classList.toggle("done", count === 0);
  els.status.classList.toggle("pending", count > 0);

  // Visual aid only: once you've typed over a highlighted placeholder, stop
  // highlighting it. (Classes only — the document's structure is never
  // touched while you type, so your cursor can't jump.)
  els.page.querySelectorAll(".ph").forEach((span) => {
    if (!isPlaceholderText(span.textContent)) span.classList.remove("ph");
  });
  return count;
}

function handlePrint() {
  const count = updatePlaceholderStatus();
  if (count > 0) {
    const message = `${count} placeholder${count === 1 ? " is" : "s are"} still unfilled (the yellow [bracketed] items). Print anyway?`;
    if (!confirm(message)) return;
  }
  window.print();
}

async function init() {
  if (!leadId) {
    showError("No lead ID provided in the URL (expected proposal.html?id=123).");
    return;
  }

  try {
    const [lead, config] = await Promise.all([Api.getLead(leadId), Api.getConfig()]);

    const backHref = `lead-detail.html?id=${lead.id}`;
    els.backToLead.href = backHref;
    els.blockedBack.href = backHref;

    const eligibility = proposalEligibility(lead);
    if (!eligibility.ok) {
      els.blockedTitle.textContent = eligibility.title;
      els.blockedReason.textContent = eligibility.reason;
      showOnly("blocked");
      return;
    }

    els.page.innerHTML = buildProposalHtml(buildProposalData(lead, config, new Date()), escapeHtml);
    document.title = `${eligibility.variant === "rebuild" ? "Website Rebuild Proposal" : "Website Proposal"} — ${lead.company_name}`; // becomes the default PDF file name
    showOnly("wrap");
    updatePlaceholderStatus();

    els.page.addEventListener("input", updatePlaceholderStatus);
    els.printBtn.addEventListener("click", handlePrint);
  } catch (err) {
    showError(err.message || "Could not load this proposal.");
  }
}

init();
