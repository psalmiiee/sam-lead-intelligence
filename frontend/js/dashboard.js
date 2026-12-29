/**
 * Ledger dashboard logic. Filtering/sorting now happens server-side (the
 * backend already supports country/industry/status/issue/sort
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
  refreshDiscoverMissing: document.getElementById("refreshDiscoverMissing"),
  refreshConfirmBtn: document.getElementById("refreshConfirmBtn"),
  refreshCancelBtn: document.getElementById("refreshCancelBtn"),
  refreshProgress: document.getElementById("refreshProgress"),
  refreshProgressTitle: document.getElementById("refreshProgressTitle"),
  refreshProgressPercent: document.getElementById("refreshProgressPercent"),
  refreshProgressBar: document.getElementById("refreshProgressBar"),
  refreshProgressDetail: document.getElementById("refreshProgressDetail"),
  refreshProgressEta: document.getElementById("refreshProgressEta"),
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
let refreshScope = { country: "", industry: "", status: "" }; // Ledger filters captured when the refresh panel opens

function buildServerFilters() {
  return {
    country: els.countryFilter.value,
    industry: els.industryFilter.value,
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

  // Not a defect, but it changes how everything else reads: these numbers
  // were measured on somebody else's page, so nothing below may be pitched.
  if (lead.website_is_own === false) {
    const why = lead.website_own_note ? escapeHtml(lead.website_own_note) : "";
    chips.push(`<span class="issue-chip unchecked" title="${why}">NOT THEIR SITE</span>`);
  }
  // The site is gone. Nothing else it says matters, so it leads.
  if (hasFinding("site_offline")) {
    chips.push(`<span class="issue-chip broken">SITE OFFLINE</span>`);
  }
  // A page that errors is the most serious thing we can report, so it leads.
  if (hasFinding("page_error")) {
    chips.push(`<span class="issue-chip broken">PAGE ERRORS</span>`);
  }
  if (hasFinding("js_errors")) {
    chips.push(`<span class="issue-chip broken">JS ERRORS</span>`);
  }
  if (lead.has_ssl === false || hasFinding("no_ssl")) {
    chips.push(`<span class="issue-chip broken">NO SSL</span>`);
  } else if (hasFinding("not_https")) {
    // The certificate itself is fine here — only some of the page is loaded
    // over http://. Calling that "NO SSL" was a claim the tool never made.
    chips.push(`<span class="issue-chip broken">MIXED CONTENT</span>`);
  }
  // mobile_friendly is always null — it came from a Lighthouse audit Google no
  // longer returns. The raw-HTML viewport check is the real measurement.
  if (hasFinding("no_viewport") || lead.has_viewport === false) {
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

// The one line you would actually say in the email, ordered by what it costs
// the owner: no site at all, then a broken or unsafe one, then one that is slow
// on the phone their customers use. Every branch reads a confirmed value or a
// stored finding — nothing is inferred, and "not checked" never appears here.
function pitchForLead(lead) {
  // The saved address is not this business's own page — measured defects on a
  // directory or a chain site say nothing about them, so there is no pitch.
  if (lead.website_is_own === false) return null;
  const findings = Array.isArray(lead.assessment_findings) ? lead.assessment_findings : [];
  const hasFinding = (id) => findings.some((f) => f && f.id === id);
  const perf = lead.performance_score;

  if (lead.has_website === false) {
    return { tag: "NEW SITE", line: "No website at all — the whole build is the pitch." };
  }
  // Checked before the SSL branches on purpose: when nothing answers, the
  // certificate result is an artifact of the site being down, not a defect.
  if (hasFinding("site_offline")) {
    return {
      tag: "NEW SITE",
      line: "The address does not open at all — visitors get an error instead of the business.",
    };
  }
  if (lead.has_ssl === false) {
    return { tag: "SSL FIX", line: "No valid certificate — Chrome shows the site as Not secure." };
  }
  // Mixed content is ranked here, alongside a missing certificate, because it
  // is the same thing to the owner: browsers can label the page "Not secure".
  // The outreach draft ranks it here too, so the email and the pitch agree.
  if (hasFinding("not_https")) {
    return { tag: "SSL FIX", line: "Parts of the page load unencrypted, so Chrome can mark it Not secure." };
  }
  if (hasFinding("page_error")) {
    return { tag: "SITE DOWN", line: "Pages fail to load, so visitors see an error instead of the business." };
  }
  if (lead.has_viewport === false || hasFinding("no_viewport")) {
    return { tag: "MOBILE FIX", line: "No mobile viewport — the site is not built for phones." };
  }
  if (perf !== null && perf !== undefined && perf < 50) {
    return { tag: "SPEED FIX", line: `PageSpeed ${perf}/100 on Google's own mobile test.` };
  }
  // A slow largest image alone is NOT a pitch. It shows up on sites scoring
  // 52-94, where the owner would rightly say the site works fine, so it is
  // left out here exactly as it is left out of the backend's pitch list.
  return null;
}

function pitchLineHtml(lead) {
  const pitch = pitchForLead(lead);
  if (!pitch) return "";
  return `<span class="pitch-line"><span class="pitch-tag">${pitch.tag}</span> ${escapeHtml(
    pitch.line
  )}</span>`;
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
        ${els.issueFilter && els.issueFilter.value === "pitchable" ? pitchLineHtml(lead) : ""}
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


let _refreshPollTimer = null;
let _refreshStartedAtMs = 0;
let _refreshFirstPoll = false;

function stopRefreshProgressPolling() {
  if (_refreshPollTimer != null) {
    if (typeof clearInterval === "function") clearInterval(_refreshPollTimer);
    if (typeof clearTimeout === "function") clearTimeout(_refreshPollTimer);
    _refreshPollTimer = null;
  }
}

function formatDuration(seconds) {
  if (!isFinite(seconds) || seconds < 0) return "calculating…";
  const s = Math.round(seconds);
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  const r = s % 60;
  if (m < 60) return `${m}m ${r}s`;
  const h = Math.floor(m / 60);
  return `${h}h ${m % 60}m`;
}

function renderRefreshProgress(progress, doneMessage) {
  if (!els.refreshProgress) return;
  const total = Math.max(0, Number(progress.total || 0));
  const processed = Math.min(total, Math.max(0, Number(progress.processed || 0)));
  const percent = total > 0
    ? Math.floor((processed / total) * 100)
    : (progress.failed ? 0 : (progress.done ? 100 : 0));
  const elapsedSec = (Date.now() - _refreshStartedAtMs) / 1000;
  let etaText = "Estimated time remaining: calculating…";
  if (progress.failed) {
    etaText = "Stopped before completing — see the message below.";
  } else if (progress.done) {
    etaText = `Completed in ${formatDuration(elapsedSec)}.`;
  } else if (processed > 0 && total > 0 && processed < total) {
    const avg = elapsedSec / processed;
    etaText = `Estimated time remaining: ~${formatDuration(avg * (total - processed))}`;
  } else if (total === 0) {
    etaText = "Estimated time remaining: —";
  }

  if (els.refreshProgressBar && els.refreshProgressBar.style) {
    els.refreshProgressBar.style.width = `${percent}%`;
  } else if (els.refreshProgressBar && els.refreshProgressBar.setAttribute) {
    els.refreshProgressBar.setAttribute("data-progress-width", `${percent}%`);
  }
  if (els.refreshProgressPercent) els.refreshProgressPercent.textContent = `${percent}%`;
  if (els.refreshProgressTitle) {
    const title = progress.failed
      ? "Refresh failed"
      : (progress.cancelled ? "Refresh cancelled" : (progress.done ? "Refresh complete" : "Refresh in progress"));
    els.refreshProgressTitle.textContent = title;
  }
  if (els.refreshProgressDetail) {
    const current = progress.current ? ` Checking: ${progress.current}.` : "";
    const summary = `${processed} of ${total} leads processed` +
      ` — ${progress.refreshed || 0} re-checked, ${progress.skipped || 0} skipped, ${progress.failed || 0} failed.` +
      (progress.discovered ? ` ${progress.discovered} website(s) found.` : "");
    els.refreshProgressDetail.textContent = (doneMessage || summary) + (progress.done || progress.cancelled || progress.failed ? "" : current);
  }
  if (els.refreshProgressEta) els.refreshProgressEta.textContent = etaText;
}

function startRefreshProgressPolling() {
  stopRefreshProgressPolling();
  _refreshStartedAtMs = Date.now();
  _refreshFirstPoll = true;
  renderRefreshProgress({ total: 0, processed: 0, running: true, done: false }, "Preparing refresh…");
  if (!window.Api || typeof Api.getRefreshProgress !== "function") {
    // Progress endpoint not available in this client build; final result still reports completion.
    renderRefreshProgress({ total: 0, processed: 0, running: true, done: false }, "Refreshing… progress details unavailable, waiting for completion.");
    return;
  }
  const poll = async () => {
    try {
      const progress = await Api.getRefreshProgress();
      const first = _refreshFirstPoll;
      _refreshFirstPoll = false;
      // The very first poll can still return the previous run's finished state,
      // before the server has picked up this run. Don't paint that over "Preparing…".
      if (first && progress && progress.done && !progress.running && !progress.cancelled) return;
      if (progress && (progress.running || progress.done || progress.total || progress.processed)) {
        renderRefreshProgress(progress);
      }
    } catch (_err) {
      // Progress is best-effort; the final POST result still reports completion/failure.
    }
  };
  poll();
  if (typeof setInterval === "function") {
    _refreshPollTimer = setInterval(poll, 1000);
  }
}

async function closeRefreshPanel() {
  const inFlight = !!(els.refreshConfirmBtn && els.refreshConfirmBtn.disabled);
  // "Cancel" should actually stop a running refresh (after the current lead),
  // not just hide the panel while the server keeps working.
  if (inFlight && window.Api && typeof Api.cancelRefresh === "function") {
    showToast("Cancelling refresh — it will stop after the current lead.");
    try {
      await Api.cancelRefresh();
    } catch (_err) {
      // Best effort: if unreachable, the running request will still report when done/failed.
    }
    // Keep the panel visible so the running refresh can report its final/cancelled state.
    return;
  }
  stopRefreshProgressPolling();
  els.refreshPanel.classList.add("hidden");
  els.refreshProgress.classList.add("hidden");
}

function supportsRefreshIssue(issue) {
  if (!issue || !els.refreshIssueSelect || !els.refreshIssueSelect.options) return false;
  return Array.from(els.refreshIssueSelect.options).some((option) => option.value === issue);
}

function ledgerIssueLabel(issue) {
  if (!issue) return "";
  const options = els.issueFilter && els.issueFilter.options;
  if (options) {
    const option = Array.from(options).find((o) => o.value === issue);
    if (option) return option.textContent.trim();
  }
  return issue;
}

// Copies the Ledger's current filters into the refresh batch. Runs when the
// panel opens and again whenever a Ledger filter changes while it is open, so
// the batch can never quietly widen back to leads the user filtered out.
function syncRefreshScopeFromLedger() {
  const ledgerIssue = els.issueFilter ? els.issueFilter.value : "";
  refreshScope = {
    country: (els.countryFilter && els.countryFilter.value) || "",
    industry: (els.industryFilter && els.industryFilter.value) || "",
    status: (els.statusFilter && els.statusFilter.value) || "",
  };
  if (!els.refreshIssueSelect) return null;
  const supported = supportsRefreshIssue(ledgerIssue);
  els.refreshIssueSelect.value = supported ? ledgerIssue : "";
  // "No Website Found" leads have no URL to re-check, so offer the web lookup
  // by default for exactly that batch — without it every lead in it would be
  // skipped and nothing could ever leave the view.
  if (els.refreshDiscoverMissing) {
    els.refreshDiscoverMissing.checked = ledgerIssue === "no_website";
  }
  return ledgerIssue && !supported ? ledgerIssue : null;
}

function syncRefreshScopeIfOpen() {
  if (!els.refreshPanel || els.refreshPanel.classList.contains("hidden")) return;
  const unsupported = syncRefreshScopeFromLedger();
  if (!unsupported) {
    // The filter is refreshable again, so stale text no longer describes it.
    els.refreshReport.textContent = "";
    els.refreshReport.classList.add("hidden");
    return;
  }
  // Say it out loud rather than silently refreshing the whole ledger: a
  // reminder filter (Needs Follow-Up) is not a website issue.
  els.refreshReport.textContent =
    `"${ledgerIssueLabel(unsupported)}" is a Ledger reminder filter, not a website problem, so it can't narrow this batch. ` +
    "Pick a website issue below to refresh a smaller set, or leave it on all matching leads.";
  els.refreshReport.classList.remove("hidden");
}

function openRefreshPanel() {
  // Start from the issue and filters the user is already viewing in the Ledger,
  // so the batch matches the current view instead of the whole ledger.
  const unsupported = syncRefreshScopeFromLedger();

  els.refreshReport.textContent = unsupported
    ? `"${ledgerIssueLabel(unsupported)}" is a Ledger reminder filter, not a website problem, so it can't narrow this batch. ` +
      "Pick a website issue below to refresh a smaller set, or leave it on all matching leads."
    : "";
  els.refreshReport.classList.toggle("hidden", !unsupported);
  els.refreshProgress.classList.add("hidden");
  els.refreshPanel.classList.remove("hidden");
  if (els.refreshPanel.scrollIntoView) {
    els.refreshPanel.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

async function handleRefreshConfirm(e) {
  e.preventDefault();
  const issue = els.refreshIssueSelect.value;
  const discoverMissing = !!(els.refreshDiscoverMissing && els.refreshDiscoverMissing.checked);
  const selected = els.refreshIssueSelect.selectedOptions && els.refreshIssueSelect.selectedOptions[0];
  const scopeParts = [];
  if (refreshScope.country) scopeParts.push(refreshScope.country);
  if (refreshScope.industry) scopeParts.push(refreshScope.industry);
  if (refreshScope.status) scopeParts.push(refreshScope.status);
  const scopePrefix = scopeParts.length ? `${scopeParts.join(" / ")} · ` : "";
  const scope = scopePrefix + (selected ? selected.textContent : "All matching leads with a saved website");

  els.refreshConfirmBtn.disabled = true;
  els.refreshConfirmBtn.textContent = "REFRESHING...";
  els.refreshProgress.classList.remove("hidden");
  els.refreshReport.classList.add("hidden");
  showToast("Refresh started — keep this tab open until it finishes.");
  startRefreshProgressPolling();
  try {
    const result = await Api.refreshAllLeads({
      issue,
      country: refreshScope.country,
      industry: refreshScope.industry,
      status: refreshScope.status,
      discover_missing: discoverMissing,
    });
    const cancelled = !!(result && result.cancelled);
    const lines = [
      cancelled ? `Refresh cancelled for "${scope}".` : `Refresh complete for "${scope}".`,
      `${result.refreshed} re-checked, ${result.skipped} skipped, ${result.failed} failed (${result.total} selected, ${(result.results || []).length} processed).`,
    ];
    if (result.discovered) {
      lines.push(`${result.discovered} website(s) found on the web and verified.`);
    }
    const failures = result.results.filter((r) => r.status === "failed").slice(0, 5);
    if (failures.length) {
      lines.push(`Failures: ${failures.map((r) => r.company_name).join(", ")}.`);
    }
    if (result.skipped) {
      lines.push(discoverMissing
        ? "Skipped leads had no website found on the web; their no-website status was left untouched."
        : "Skipped leads had no saved website address; their no-website status was left untouched.");
    }
    // A refresh re-measures the sites; it does not fix them. Most leads
    // therefore stay in the filter it was launched from, and saying so is the
    // only honest way to report it — a filter that empties by itself would be
    // a claim the scan cannot back up.
    if (issue && typeof result.remaining === "number") {
      lines.push(result.cleared
        ? `${result.cleared} of ${result.total} lead(s) no longer match "${scope}" and left the filter; ${result.remaining} still match it.`
        : `All ${result.total} lead(s) still match "${scope}" — the re-check measured the same problem, so nothing left the filter.`);
    }
    // Show final state clearly before/with the final report.
    renderRefreshProgress({
      running: false, done: true, cancelled, total: result.total || 0, processed: (result.results || []).length,
      refreshed: result.refreshed || 0, skipped: result.skipped || 0,
      failed: result.failed || 0, discovered: result.discovered || 0,
    }, cancelled
      ? `Refresh cancelled. ${result.refreshed} re-checked, ${result.skipped} skipped, ${result.failed} failed.`
      : `Refresh complete — 100%. ${result.refreshed} re-checked, ${result.skipped} skipped, ${result.failed} failed.`);
    els.refreshReport.textContent = lines.join("\n");
    els.refreshReport.classList.remove("hidden");
    showToast(cancelled
      ? `Refresh cancelled — ${result.refreshed} re-checked, ${result.skipped} skipped, ${result.failed} failed.`
      : `Refresh complete — ${result.refreshed} lead(s) re-checked, ${result.skipped} skipped, ${result.failed} failed.`);
    await loadLeads();
  } catch (err) {
    try {
      const progress = await Api.getRefreshProgress();
      if (progress && (progress.processed || progress.total || progress.done)) {
        renderRefreshProgress({ ...progress, running: false, done: true, failed: true }, "Refresh failed before completion.");
      } else {
        renderRefreshProgress({ running: false, done: true, failed: true, total: 0, processed: 0, refreshed: 0, skipped: 0, failed: 0, discovered: 0 }, "Refresh failed.");
      }
    } catch (_e) {
      renderRefreshProgress({ running: false, done: true, failed: true, total: 0, processed: 0, refreshed: 0, skipped: 0, failed: 0, discovered: 0 }, "Refresh failed.");
    }
    els.refreshReport.textContent = `Refresh failed: ${err.message}`;
    els.refreshReport.classList.remove("hidden");
    showToast(err.message);
  } finally {
    stopRefreshProgressPolling();
    els.refreshConfirmBtn.disabled = false;
    els.refreshConfirmBtn.textContent = "CONFIRM REFRESH";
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

// Keyboard shortcuts
function setupKeyboardShortcuts() {
  document.addEventListener("keydown", (e) => {
    // Don't trigger shortcuts when typing in inputs
    if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT" || e.target.tagName === "TEXTAREA") {
      return;
    }

    // Ctrl/Cmd + K -> focus search
    if ((e.ctrlKey || e.metaKey) && e.key === "k") {
      e.preventDefault();
      els.leadSearchInput.focus();
      els.leadSearchInput.select();
    }

    // Escape -> clear search, close panels
    if (e.key === "Escape") {
      if (!els.discoverPanel.classList.contains("hidden")) {
        els.discoverPanel.classList.add("hidden");
      } else if (!els.refreshPanel.classList.contains("hidden")) {
        closeRefreshPanel();
      } else if (els.leadSearchInput.value) {
        els.leadSearchInput.value = "";
        renderLedger();
      }
    }

    // Ctrl/Cmd + Enter on search -> go to first result
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && document.activeElement === els.leadSearchInput) {
      const visible = applySearch(allLeads);
      if (visible.length > 0) {
        window.location.href = `lead-detail.html?id=${visible[0].id}`;
      }
    }

    // Arrow keys for row navigation (when table focused)
    if ((e.key === "ArrowDown" || e.key === "ArrowUp") && document.activeElement === els.leadSearchInput) {
      const visible = applySearch(allLeads);
      if (visible.length > 0) {
        window.location.href = `lead-detail.html?id=${visible[0].id}`;
      }
    }
  });
}

// Sticky table header scroll shadow
function setupTableScrollShadow() {
  const tableWrap = els.tableWrap;
  if (!tableWrap) return;

  let scrollTimeout;
  tableWrap.addEventListener("scroll", () => {
    if (scrollTimeout) return;
    scrollTimeout = setTimeout(() => {
      const atTop = tableWrap.scrollTop <= 1;
      document.body.classList.toggle("table-scrolled", !atTop);
      scrollTimeout = null;
    }, 10);
  }, { passive: true });
}

async function init() {
  await loadStatus();
  applyUrlParams();
  await loadLeads();
  setupKeyboardShortcuts();
  setupTableScrollShadow();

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
  if (els.refreshIssueSelect && els.refreshDiscoverMissing) {
    els.refreshIssueSelect.addEventListener("change", () => {
      els.refreshDiscoverMissing.checked = els.refreshIssueSelect.value === "no_website";
    });
  }

  // Search stays instant/client-side; everything else re-queries the server.
  els.leadSearchInput.addEventListener("input", renderLedger);

  [els.countryFilter, els.industryFilter, els.statusFilter, els.issueFilter, els.sortSelect].forEach(
    (el) => {
      el.addEventListener("change", () => {
        selectedIds.clear(); // selection shouldn't silently carry across a different filtered set
        syncRefreshScopeIfOpen(); // an open refresh panel follows the new filter
        loadLeads();
      });
    }
  );

  els.resetFiltersBtn.addEventListener("click", () => {
    els.leadSearchInput.value = "";
    els.countryFilter.value = "";
    els.industryFilter.value = "";
    els.statusFilter.value = "";
    els.issueFilter.value = "";
    els.sortSelect.value = "score_desc";
    selectedIds.clear();
    syncRefreshScopeIfOpen();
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
