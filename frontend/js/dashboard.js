/**
 * Ledger dashboard logic. Filtering/sorting now happens server-side (the
 * backend already supports country/industry/min_score/status/issue/sort
 * query params) — only the free-text search box stays client-side, for
 * instant-as-you-type filtering without a round trip.
 */

const els = {
  configWarning: document.getElementById("configWarning"),

  leadSearchInput: document.getElementById("leadSearchInput"),
  toggleDiscoverBtn: document.getElementById("toggleDiscoverBtn"),
  exportCsvBtn: document.getElementById("exportCsvBtn"),

  countryFilter: document.getElementById("countryFilter"),
  industryFilter: document.getElementById("industryFilter"),
  scoreFilter: document.getElementById("scoreFilter"),
  statusFilter: document.getElementById("statusFilter"),
  issueFilter: document.getElementById("issueFilter"),
  sortSelect: document.getElementById("sortSelect"),
  resetFiltersBtn: document.getElementById("resetFiltersBtn"),

  discoverPanel: document.getElementById("discoverPanel"),
  closeDiscoverBtn: document.getElementById("closeDiscoverBtn"),
  discoverIndustry: document.getElementById("discoverIndustry"),
  discoverCity: document.getElementById("discoverCity"),
  discoverCountry: document.getElementById("discoverCountry"),
  discoverSubmitBtn: document.getElementById("discoverSubmitBtn"),

  refreshAllBtn: document.getElementById("refreshAllBtn"),
  refreshPanel: document.getElementById("refreshPanel"),
  closeRefreshBtn: document.getElementById("closeRefreshBtn"),
  refreshIssueSelect: document.getElementById("refreshIssueSelect"),
  refreshConfirmBtn: document.getElementById("refreshConfirmBtn"),
  refreshCancelBtn: document.getElementById("refreshCancelBtn"),
  refreshProgress: document.getElementById("refreshProgress"),
  refreshReport: document.getElementById("refreshReport"),

  summaryTotal: document.getElementById("summaryTotal"),
  summaryHigh: document.getElementById("summaryHigh"),

  loadingState: document.getElementById("loadingState"),
  errorState: document.getElementById("errorState"),
  errorMessage: document.getElementById("errorMessage"),
  emptyState: document.getElementById("emptyState"),
  tableWrap: document.getElementById("tableWrap"),
  ledgerBody: document.getElementById("ledgerBody"),

  selectAllCheckbox: document.getElementById("selectAllCheckbox"),
  bulkActionBar: document.getElementById("bulkActionBar"),
  selectedCountLabel: document.getElementById("selectedCountLabel"),
  bulkDeleteBtn: document.getElementById("bulkDeleteBtn"),
  bulkStatusSelect: document.getElementById("bulkStatusSelect"),
  bulkStatusBtn: document.getElementById("bulkStatusBtn"),
};

let allLeads = []; // server-filtered/sorted result, before the client-side search box narrows it further
let selectedIds = new Set();

function buildServerFilters() {
  return {
    country: els.countryFilter.value,
    industry: els.industryFilter.value,
    min_score: els.scoreFilter.value,
    status: els.statusFilter.value,
    issue: els.issueFilter.value,
    sort: els.sortSelect.value,
  };
}

function issueChipsForLead(lead) {
  const chips = [];

  if (lead.has_website === null || lead.has_website === undefined) {
    chips.push(`<span class="issue-chip not-checked">WEBSITE NOT CHECKED</span>`);
    return chips.join("");
  }

  if (lead.has_website === false) {
    chips.push(`<span class="issue-chip no-website">NO WEBSITE FOUND</span>`);
    return chips.join("");
  }

  const findings = Array.isArray(lead.assessment_findings) ? lead.assessment_findings : [];
  const toolNotes = Array.isArray(lead.assessment_tool_notes) ? lead.assessment_tool_notes : [];
  const hasFinding = (id) => findings.some((f) => f.id === id);
  const hasCategory = (name) => findings.some((f) => f.category === name);

  // A page that errors is the most serious thing we can report, so it leads.
  if (hasFinding("page_error")) {
    chips.push(`<span class="issue-chip broken">PAGE ERRORS</span>`);
  }
  if (hasFinding("js_errors")) {
    chips.push(`<span class="issue-chip broken">JS ERRORS</span>`);
  }
  if (hasFinding("no_ssl") || hasFinding("not_https") || lead.has_ssl === false) {
    chips.push(`<span class="issue-chip broken">NO SSL</span>`);
  }
  if (hasFinding("no_viewport") || lead.has_viewport === false || lead.mobile_friendly === false) {
    chips.push(`<span class="issue-chip broken">FAILS MOBILE</span>`);
  }
  if (hasCategory("performance")) {
    const perf = lead.performance_score;
    chips.push(
      `<span class="issue-chip slow">${
        perf === null || perf === undefined ? "SLOW" : `SLOW (${perf}/100)`
      }</span>`
    );
  } else if (
    lead.performance_score !== null &&
    lead.performance_score !== undefined &&
    lead.performance_score < 50
  ) {
    // Legacy rows written before category scores existed.
    chips.push(`<span class="issue-chip slow">SLOW (${lead.performance_score}/100)</span>`);
  }
  if (hasCategory("accessibility")) {
    chips.push(`<span class="issue-chip slow">ACCESSIBILITY</span>`);
  }
  if (hasCategory("seo")) {
    chips.push(`<span class="issue-chip slow">SEO</span>`);
  }

  if (chips.length === 0) {
    // "No issues detected" is a claim. Only make it when the checks ran.
    if (toolNotes.length > 0) {
      chips.push(`<span class="issue-chip unchecked" title="${escapeHtml(toolNotes.join(" "))}">PARTLY UNCHECKED</span>`);
    } else {
      chips.push(`<span class="issue-chip passed">NO ISSUES DETECTED</span>`);
    }
  }
  return chips.join("");
}

function scoreIndicatorHtml(lead) {
  if (lead.lead_score === null || lead.lead_score === undefined || !lead.lead_score_tier) {
    return `<span class="score-indicator tier-unscored"><span class="pip"></span>—</span>`;
  }
  const tierClass = scoreTierClass(lead.lead_score_tier);
  return `<span class="score-indicator ${tierClass}"><span class="pip"></span>${lead.lead_score}</span>`;
}

function renderRow(lead) {
  const domain = lead.website_url ? lead.website_url.replace(/^https?:\/\//, "") : "";
  const checked = selectedIds.has(lead.id) ? "checked" : "";
  return `
    <tr data-id="${lead.id}">
      <td><input type="checkbox" class="row-checkbox" data-id="${lead.id}" ${checked} /></td>
      <td class="company-cell">
        <span class="company-name">${escapeHtml(lead.company_name)}</span>
        <span class="country-tag">${escapeHtml(lead.country)}</span>
        ${domain ? `<span class="domain">${escapeHtml(domain)}</span>` : ""}
        ${issueChipsForLead(lead)}
      </td>
      <td>${escapeHtml(lead.industry || "")}</td>
      <td>${scoreIndicatorHtml(lead)}</td>
      <td><span class="status-badge ${statusBadgeClass(lead.status)}">${escapeHtml(lead.status)}</span></td>
    </tr>
  `;
}

function applySearch(leads) {
  const search = els.leadSearchInput.value.trim().toLowerCase();
  if (!search) return leads;
  return leads.filter(
    (lead) =>
      lead.company_name.toLowerCase().includes(search) ||
      (lead.website_url || "").toLowerCase().includes(search) ||
      (lead.industry || "").toLowerCase().includes(search)
  );
}

function updateBulkActionBar() {
  const count = selectedIds.size;
  els.selectedCountLabel.textContent = `${count} selected`;
  els.bulkActionBar.classList.toggle("hidden", count === 0);
}

function renderLedger() {
  const visible = applySearch(allLeads);

  els.summaryTotal.textContent = visible.length;
  els.summaryHigh.textContent = visible.filter((l) => l.lead_score_tier === "High").length;

  if (visible.length === 0) {
    els.tableWrap.classList.add("hidden");
    els.emptyState.classList.remove("hidden");
    els.selectAllCheckbox.checked = false;
    return;
  }

  els.emptyState.classList.add("hidden");
  els.tableWrap.classList.remove("hidden");
  els.ledgerBody.innerHTML = visible.map(renderRow).join("");

  const visibleIds = visible.map((l) => l.id);
  els.selectAllCheckbox.checked = visibleIds.length > 0 && visibleIds.every((id) => selectedIds.has(id));

  els.ledgerBody.querySelectorAll("tr").forEach((row) => {
    row.addEventListener("click", (e) => {
      if (e.target.closest(".row-checkbox")) return; // checkbox clicks shouldn't navigate
      window.location.href = `lead-detail.html?id=${row.dataset.id}`;
    });
  });

  els.ledgerBody.querySelectorAll(".row-checkbox").forEach((cb) => {
    cb.addEventListener("click", (e) => e.stopPropagation());
    cb.addEventListener("change", () => {
      const id = parseInt(cb.dataset.id, 10);
      if (cb.checked) {
        selectedIds.add(id);
      } else {
        selectedIds.delete(id);
      }
      els.selectAllCheckbox.checked = visibleIds.every((vid) => selectedIds.has(vid));
      updateBulkActionBar();
    });
  });

  updateBulkActionBar();
}

async function loadLeads() {
  els.loadingState.classList.remove("hidden");
  els.errorState.classList.add("hidden");
  try {
    allLeads = await Api.listLeads(buildServerFilters());
    els.loadingState.classList.add("hidden");
    renderLedger();
  } catch (err) {
    els.loadingState.classList.add("hidden");
    els.errorState.classList.remove("hidden");
    els.errorMessage.textContent = err.message || "Unknown error.";
  }
}

async function loadStatus() {
  try {
    const status = await Api.status();
    const warnings = [];
    if (!status.discovery_configured) {
      warnings.push("Discovery is off — set your LocationIQ key in Config to find new leads.");
    }
    if (!status.enrichment_configured) {
      warnings.push("Email enrichment is off — set your Hunter.io key in Config.");
    }
    if (!status.pagespeed_configured) {
      warnings.push(
        "No PageSpeed key — performance, mobile and screenshot checks will fail. Add a free key in Config."
      );
    }
    if (warnings.length > 0) {
      els.configWarning.textContent = warnings.join(" // ");
      els.configWarning.classList.remove("hidden");
    } else {
      els.configWarning.classList.add("hidden");
    }
  } catch (err) {
    // Non-fatal — the rest of the page still works even if the status check fails.
  }
}


function closeRefreshPanel() {
  els.refreshPanel.classList.add("hidden");
  els.refreshProgress.classList.add("hidden");
}

function openRefreshPanel() {
  // Start from the issue the user is already viewing in the Ledger. If it is
  // a reminder filter rather than a website issue, leave the panel on "all".
  const ledgerIssue = els.issueFilter.value;
  const supported = els.refreshIssueSelect.options
    ? Array.from(els.refreshIssueSelect.options).some((option) => option.value === ledgerIssue)
    : false;
  els.refreshIssueSelect.value = supported ? ledgerIssue : "";

  els.refreshReport.textContent = "";
  els.refreshReport.classList.add("hidden");
  els.refreshProgress.classList.add("hidden");
  els.refreshPanel.classList.remove("hidden");
  if (els.refreshPanel.scrollIntoView) {
    els.refreshPanel.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

async function handleRefreshConfirm(e) {
  e.preventDefault();
  const issue = els.refreshIssueSelect.value;
  const selected = els.refreshIssueSelect.selectedOptions && els.refreshIssueSelect.selectedOptions[0];
  const scope = selected ? selected.textContent : "All leads with a saved website";

  els.refreshConfirmBtn.disabled = true;
  els.refreshConfirmBtn.textContent = "REFRESHING...";
  els.refreshProgress.classList.remove("hidden");
  showToast("Refresh started — keep this tab open until it finishes.");
  els.refreshReport.classList.add("hidden");
  try {
    const result = await Api.refreshAllLeads(issue);
    const lines = [
      `Refresh complete for "${scope}".`,
      `${result.refreshed} re-checked, ${result.skipped} skipped, ${result.failed} failed (${result.total} selected).`,
    ];
    const failures = result.results.filter((r) => r.status === "failed").slice(0, 5);
    if (failures.length) {
      lines.push(`Failures: ${failures.map((r) => r.company_name).join(", ")}.`);
    }
    if (result.skipped) {
      lines.push("Skipped leads had no saved website address; their no-website status was left untouched.");
    }
    els.refreshReport.textContent = lines.join("\n");
    els.refreshReport.classList.remove("hidden");
    showToast(`Refreshed ${result.refreshed} lead(s); ${result.skipped} skipped, ${result.failed} failed.`);
    await loadLeads();
  } catch (err) {
    els.refreshReport.textContent = `Refresh failed: ${err.message}`;
    els.refreshReport.classList.remove("hidden");
    showToast(err.message);
  } finally {
    els.refreshConfirmBtn.disabled = false;
    els.refreshConfirmBtn.textContent = "CONFIRM REFRESH";
    els.refreshProgress.classList.add("hidden");
  }
}

async function handleDiscoverSubmit(e) {
  e.preventDefault();
  const payload = {
    industry: els.discoverIndustry.value.trim(),
    city: els.discoverCity.value.trim(),
    country: els.discoverCountry.value,
    max_results: 20,
  };

  els.discoverSubmitBtn.disabled = true;
  els.discoverSubmitBtn.textContent = "SCANNING...";
  try {
    const newLeads = await Api.discoverLeads(payload);
    showToast(`Discovery complete — ${newLeads.length} new lead(s) added.`);
    els.discoverPanel.classList.add("hidden");
    await loadLeads();
  } catch (err) {
    showToast(err.message);
  } finally {
    els.discoverSubmitBtn.disabled = false;
    els.discoverSubmitBtn.textContent = "RUN SCAN";
  }
}

async function handleBulkDelete() {
  const ids = Array.from(selectedIds);
  if (ids.length === 0) return;
  if (!confirm(`Delete ${ids.length} selected lead(s)? They'll move to Recently Deleted and can be undone there.`)) {
    return;
  }
  try {
    const result = await Api.bulkDeleteLeads(ids);
    showToast(`${result.deleted} lead(s) moved to Recently Deleted.`);
    selectedIds.clear();
    await loadLeads();
  } catch (err) {
    showToast(err.message);
  }
}

async function handleBulkStatus() {
  const ids = Array.from(selectedIds);
  if (ids.length === 0) return;
  const status = els.bulkStatusSelect.value;
  if (!confirm(`Set ${ids.length} selected lead(s) to "${status}"?`)) return;
  try {
    const result = await Api.bulkUpdateStatus(ids, status);
    showToast(`${result.updated} lead(s) updated to ${status}.`);
    selectedIds.clear();
    await loadLeads();
  } catch (err) {
    showToast(err.message);
  }
}

function applyUrlParams() {
  // Lets Inspect's clickable Geography/Industry/Issue rows pre-filter this
  // page by linking to index.html?country=GB, ?industry=..., or ?issue=...
  const params = new URLSearchParams(window.location.search);
  const country = params.get("country");
  const industry = params.get("industry");
  const issue = params.get("issue");

  if (country) els.countryFilter.value = country;
  if (industry) els.industryFilter.value = industry;
  if (issue) els.issueFilter.value = issue;
}

async function init() {
  await loadStatus();
  applyUrlParams();
  await loadLeads();

  els.toggleDiscoverBtn.addEventListener("click", () => {
    els.discoverPanel.classList.toggle("hidden");
  });
  els.closeDiscoverBtn.addEventListener("click", () => {
    els.discoverPanel.classList.add("hidden");
  });
  els.discoverPanel.addEventListener("submit", handleDiscoverSubmit);
  els.refreshAllBtn.addEventListener("click", openRefreshPanel);
  els.closeRefreshBtn.addEventListener("click", closeRefreshPanel);
  els.refreshCancelBtn.addEventListener("click", closeRefreshPanel);
  els.refreshPanel.addEventListener("submit", handleRefreshConfirm);

  // Search stays instant/client-side; everything else re-queries the server.
  els.leadSearchInput.addEventListener("input", renderLedger);

  [els.countryFilter, els.industryFilter, els.scoreFilter, els.statusFilter, els.issueFilter, els.sortSelect].forEach(
    (el) => {
      el.addEventListener("change", () => {
        selectedIds.clear(); // selection shouldn't silently carry across a different filtered set
        loadLeads();
      });
    }
  );

  els.resetFiltersBtn.addEventListener("click", () => {
    els.leadSearchInput.value = "";
    els.countryFilter.value = "";
    els.industryFilter.value = "";
    els.scoreFilter.value = "";
    els.statusFilter.value = "";
    els.issueFilter.value = "";
    els.sortSelect.value = "score_desc";
    selectedIds.clear();
    loadLeads();
  });

  els.exportCsvBtn.addEventListener("click", () => {
    window.open(Api.exportUrl("csv"), "_blank");
  });

  els.selectAllCheckbox.addEventListener("change", () => {
    const visible = applySearch(allLeads);
    if (els.selectAllCheckbox.checked) {
      visible.forEach((l) => selectedIds.add(l.id));
    } else {
      visible.forEach((l) => selectedIds.delete(l.id));
    }
    renderLedger();
  });

  els.bulkDeleteBtn.addEventListener("click", handleBulkDelete);
  els.bulkStatusBtn.addEventListener("click", handleBulkStatus);
}

init();
