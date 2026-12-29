/**
 * Inspect page: a clickable version of Stats' geography/industry/issue
 * breakdown (reuses the same /api/stats data — no new backend endpoint
 * needed for that part), plus Recently Deleted management.
 */

const COUNTRY_LABELS = {
  US: "US",
  NL: "NL",
  GB: "UK",
  CA: "Canada",
  DE: "Germany",
  CH: "Switzerland",
  AU: "Australia",
  AE: "UAE",
};

const INDUSTRY_LABELS = {
  retail: "Retail",
  "professional services": "Professional Services",
  hospitality: "Hospitality",
  healthcare: "Healthcare",
  automotive: "Automotive",
  "construction & home services": "Construction & Home Services",
  "beauty & wellness": "Beauty & Wellness",
  "fitness & recreation": "Fitness & Recreation",
  "real estate": "Real Estate",
  "food & beverage": "Food & Beverage",
  "pet services": "Pet Services",
  "financial services": "Financial Services",
  "education & training": "Education & Training",
};

// One row per issue the Ledger can actually filter on. Retired filters are
// gone from here too, so no row links to a filter that would answer 400.
const ISSUE_LABELS = {
  no_website: "No Website Found",
  no_ssl: "No Valid SSL",
  page_error: "Page Errors",
  site_offline: "Site Offline",
  page_errors: "Any Page/SSL Error",
  low_performance: "Low Performance Score (<50)",
  slow_lcp: "Slow LCP",
  blocking_time: "High Blocking Time",
};

const els = {
  loading: document.getElementById("inspectLoading"),
  error: document.getElementById("inspectError"),
  errorBody: document.getElementById("inspectErrorBody"),
  page: document.getElementById("inspectPage"),

  geoRows: document.getElementById("geoRows"),
  industryRows: document.getElementById("industryRows"),
  issueRows: document.getElementById("issueRows"),
  followupRows: document.getElementById("followupRows"),

  deletedRows: document.getElementById("deletedRows"),
  deletedEmptyState: document.getElementById("deletedEmptyState"),
};

function renderClickableRow(label, count, href, clickable = true) {
  if (!clickable) {
    return `
      <div class="count-row" title="Doesn't match a single filter — view individually from the Leads panel">
        <span style="color: var(--text-muted);">${escapeHtml(label)}</span>
        <span class="count-row-value">${count}</span>
      </div>`;
  }
  return `
    <a class="count-row clickable-row" href="${href}">
      <span>${escapeHtml(label)}</span>
      <span class="count-row-value">${count}</span>
    </a>`;
}

function renderGeoRows(byCountry) {
  els.geoRows.innerHTML = Object.entries(COUNTRY_LABELS)
    .map(([code, label]) => renderClickableRow(label, byCountry[code] || 0, `index.html?country=${encodeURIComponent(code)}`))
    .join("");
}

function renderIndustryRows(byIndustry) {
  const fixedRows = Object.entries(INDUSTRY_LABELS)
    .map(([value, label]) => renderClickableRow(label, byIndustry[value] || 0, `index.html?industry=${encodeURIComponent(value)}`))
    .join("");
  // "Other" doesn't correspond to one filterable value, so it's shown but
  // not clickable — an honest row, not a broken link.
  const otherRow = renderClickableRow("Other", byIndustry["Other"] || 0, "", false);
  els.industryRows.innerHTML = fixedRows + otherRow;
}

function renderIssueRows(stats) {
  const counts = {
    no_website: stats.issue_no_website,
    no_ssl: stats.issue_no_ssl,
    page_error: stats.issue_page_error,
    site_offline: stats.issue_site_offline,
    page_errors: stats.issue_page_errors,
    low_performance: stats.issue_low_performance,
    slow_lcp: stats.issue_slow_lcp,
    blocking_time: stats.issue_blocking_time,
  };
  els.issueRows.innerHTML = Object.entries(ISSUE_LABELS)
    .map(([value, label]) => renderClickableRow(label, counts[value] || 0, `index.html?issue=${encodeURIComponent(value)}`))
    .join("");
}

function renderFollowupRows(stats) {
  els.followupRows.innerHTML = renderClickableRow(
    "Needs Follow-Up (contacted, no change past your reminder threshold)",
    stats.needs_followup_count || 0,
    "index.html?issue=needs_followup"
  );
}

function formatDeletedDate(isoString) {
  if (!isoString) return "";
  return new Date(isoString).toLocaleString();
}

async function loadDeletedLeads() {
  try {
    const deleted = await Api.getDeletedLeads();
    if (deleted.length === 0) {
      els.deletedEmptyState.classList.remove("hidden");
      els.deletedRows.innerHTML = "";
      return;
    }
    els.deletedEmptyState.classList.add("hidden");
    els.deletedRows.innerHTML = deleted
      .map(
        (lead) => `
      <div class="count-row" data-id="${lead.id}">
        <span>
          ${escapeHtml(lead.company_name)}
          <span style="color: var(--text-muted); font-size: 0.75rem; margin-left: 0.5rem;">deleted ${formatDeletedDate(lead.deleted_at)}</span>
        </span>
        <span style="display:flex; gap:0.375rem;">
          <button class="btn btn-secondary undo-btn" data-id="${lead.id}" style="height:24px; padding:0 0.5rem; font-size:0.625rem;">Undo</button>
          <button class="btn btn-destructive permanent-btn" data-id="${lead.id}" style="height:24px; padding:0 0.5rem; font-size:0.625rem;">Delete Permanently</button>
        </span>
      </div>`
      )
      .join("");

    els.deletedRows.querySelectorAll(".undo-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await Api.restoreLead(btn.dataset.id);
          showToast("Lead restored.");
          await loadDeletedLeads();
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    const restoreAllBtn = document.getElementById("restoreAllBtn");
  if (restoreAllBtn) {
    restoreAllBtn.onclick = async () => {
      if (!confirm("Restore all deleted leads?")) return;
      try {
        const r = await Api.restoreAllDeletedLeads();
        showToast(`${r.restored} lead(s) restored.`);
        await loadDeletedLeads();
      } catch (err) {
        showToast(err.message);
      }
    };
  }

  els.deletedRows.querySelectorAll(".permanent-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Permanently delete this lead? This cannot be undone.")) return;
        try {
          await Api.permanentlyDeleteLead(btn.dataset.id);
          showToast("Lead permanently deleted.");
          await loadDeletedLeads();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  } catch (err) {
    showToast(err.message);
  }
}

async function loadInspect() {
  els.loading.classList.remove("hidden");
  els.error.classList.add("hidden");
  els.page.classList.add("hidden");

  try {
    const stats = await Api.getStats();
    renderGeoRows(stats.by_country);
    renderIndustryRows(stats.by_industry);
    renderIssueRows(stats);
    renderFollowupRows(stats);

    await loadDeletedLeads();

    els.loading.classList.add("hidden");
    els.page.classList.remove("hidden");
  } catch (err) {
    els.loading.classList.add("hidden");
    els.error.classList.remove("hidden");
    els.errorBody.textContent = err.message || "Unknown error.";
  }
}

loadInspect();
