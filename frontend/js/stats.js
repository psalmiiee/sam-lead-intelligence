/**
 * Every number rendered here comes straight from Api.getStats() — no
 * client-side estimation, no placeholder fill-in.
 */

const TIER_COLORS = { High: "#f59e0b", Medium: "#818cf8", Low: "#64748b", "Not Scored": "#475569" };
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
  Other: "Other",
};

const els = {
  loading: document.getElementById("statsLoading"),
  error: document.getElementById("statsError"),
  errorBody: document.getElementById("statsErrorBody"),
  page: document.getElementById("statsPage"),

  totalLeads: document.getElementById("statTotalLeads"),
  suppressed: document.getElementById("statSuppressed"),
  drafts: document.getElementById("statDrafts"),

  tierBars: document.getElementById("tierBars"),
  rangeRows: document.getElementById("rangeRows"),
  statusRows: document.getElementById("statusRows"),
  geoRows: document.getElementById("geoRows"),
  industryRows: document.getElementById("industryRows"),
  issueRows: document.getElementById("issueRows"),

  outcomeRows: document.getElementById("outcomeRows"),
  winRateValue: document.getElementById("winRateValue"),
  wonValueRows: document.getElementById("wonValueRows"),
  wonValueGapNote: document.getElementById("wonValueGapNote"),
};

function renderOutcomes(byOutcome) {
  // "No Outcome" is listed plainly, not muted and not hidden: it is the
  // honest statement that most leads simply have not produced anything yet,
  // and a breakdown that quietly dropped them would not add up.
  const order = ["Won", "Lost", "No Reply", "No Outcome"];
  renderCountRows(
    els.outcomeRows,
    order.filter((k) => k in byOutcome).map((k) => [k, byOutcome[k]])
  );
}

function renderWinRate(winRate) {
  // An em dash, not "0%". With nothing decided there is no win rate — 0%
  // would claim you have lost every deal you never actually lost.
  els.winRateValue.textContent = winRate === null || winRate === undefined ? "—" : `${winRate}%`;
}

const CURRENCY_SYMBOLS = { EUR: "€", USD: "$", GBP: "£", CHF: "CHF ", AED: "AED ", AUD: "A$" };
const CURRENCY_LOCALES = {
  EUR: "de-DE",
  USD: "en-US",
  GBP: "en-GB",
  CHF: "de-CH",
  AED: "en-AE",
  AUD: "en-AU",
};

function formatMoney(amount, currency) {
  const locale = CURRENCY_LOCALES[currency];
  if (locale) {
    try {
      return new Intl.NumberFormat(locale, { style: "currency", currency }).format(amount);
    } catch (_) {
      /* fall through to the plain form below */
    }
  }
  // Unknown-but-valid code: show the code itself rather than a guessed
  // symbol, so the number can never be misread as a different currency.
  const symbol = CURRENCY_SYMBOLS[currency];
  const rounded = Math.round(amount * 100) / 100;
  return symbol
    ? `${symbol}${rounded.toLocaleString()}`
    : `${rounded.toLocaleString()} ${currency}`;
}

function renderWonValues(byCurrency, wonWithoutValue) {
  const codes = Object.keys(byCurrency || {}).sort();
  if (codes.length === 0) {
    els.wonValueRows.innerHTML =
      '<div class="config-note">No won deal has a value entered yet, so there is nothing to total.</div>';
  } else {
    els.wonValueRows.innerHTML = codes
      .map(
        (code) => `
        <div class="count-row">
          <span>${escapeHtml(code)}</span>
          <span class="count-row-value">${escapeHtml(formatMoney(byCurrency[code], code))}</span>
        </div>`
      )
      .join("");
  }

  if (wonWithoutValue > 0) {
    els.wonValueGapNote.textContent =
      wonWithoutValue === 1
        ? "1 won deal has no value entered, so these totals are incomplete."
        : `${wonWithoutValue} won deals have no value entered, so these totals are incomplete.`;
  } else {
    els.wonValueGapNote.textContent = "";
  }
}

function renderTierBars(byTier) {
  // "Not Scored" is listed last and deliberately styled as muted/neutral —
  // it isn't a quality tier, it's an honest "we don't know yet" bucket.
  const order = ["High", "Medium", "Low", "Not Scored"];
  const max = Math.max(1, ...order.map((t) => byTier[t] || 0));
  els.tierBars.innerHTML = order
    .map((tier) => {
      const count = byTier[tier] || 0;
      const pct = Math.round((count / max) * 100);
      const color = TIER_COLORS[tier];
      return `
        <div class="bar-row">
          <div class="bar-label-row">
            <span><span class="bar-dot" style="background:${color}"></span>${escapeHtml(tier)}</span>
            <span class="bar-count" style="color:${color}">${count}</span>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width:${pct}%; background:${color}"></div>
          </div>
        </div>`;
    })
    .join("");
}

function renderStatusRows(byStatus) {
  const order = ["New", "Contacted", "Responded", "Not Interested", "Passed"];
  els.statusRows.innerHTML = order
    .map((status) => {
      const count = byStatus[status] || 0;
      const badgeClass = statusBadgeClass(status);
      return `
        <div class="count-row">
          <span class="status-badge ${badgeClass}">${escapeHtml(status)}</span>
          <span class="count-row-value">${count}</span>
        </div>`;
    })
    .join("");
}

function renderCountRows(container, entries) {
  container.innerHTML = entries
    .map(
      ([label, count]) => `
        <div class="count-row">
          <span>${escapeHtml(label)}</span>
          <span class="count-row-value">${count}</span>
        </div>`
    )
    .join("");
}

async function loadStats() {
  els.loading.classList.remove("hidden");
  els.error.classList.add("hidden");
  els.page.classList.add("hidden");

  try {
    const stats = await Api.getStats();

    els.totalLeads.textContent = stats.total_leads;
    els.suppressed.textContent = stats.suppressed_count;
    els.drafts.textContent = stats.outreach_drafts_count;

    renderCountRows(els.rangeRows, [
      ["Lead Score (min–max)", `${stats.lead_score_min ?? "—"} – ${stats.lead_score_max ?? "—"}`],
      ["Performance Score (min–max)", `${stats.performance_score_min ?? "—"} – ${stats.performance_score_max ?? "—"}`],
      ["First Assessed", stats.assessed_first ? stats.assessed_first.slice(0, 10) : "—"],
      ["Last Assessed", stats.assessed_last ? stats.assessed_last.slice(0, 10) : "—"],
    ]);

    renderTierBars(stats.by_tier);
    renderStatusRows(stats.by_status);

    renderCountRows(els.geoRows, [
      ["US", stats.by_country.US || 0],
      ["NL", stats.by_country.NL || 0],
      ["UK", stats.by_country.GB || 0],
      ["Canada", stats.by_country.CA || 0],
      ["Germany", stats.by_country.DE || 0],
      ["Switzerland", stats.by_country.CH || 0],
      ["Australia", stats.by_country.AU || 0],
      ["UAE", stats.by_country.AE || 0],
    ]);

    renderCountRows(
      els.industryRows,
      Object.keys(INDUSTRY_LABELS)
        .filter((key) => key in stats.by_industry)
        .map((key) => [INDUSTRY_LABELS[key], stats.by_industry[key]])
    );

    renderOutcomes(stats.by_outcome || {});
    renderWinRate(stats.win_rate);
    renderWonValues(stats.won_value_by_currency, stats.won_without_value);

    renderCountRows(els.issueRows, [
      ["Website Not Checked", stats.issue_not_checked || 0],
      ["No Website Found (confirmed)", stats.issue_no_website || 0],
      ["No Valid SSL", stats.issue_no_ssl || 0],
      ["Fails Mobile Usability", stats.issue_mobile_fail || 0],
      ["No Mobile Viewport", stats.issue_no_viewport || 0],
      ["Page Errors", stats.issue_page_error || 0],
      ["JavaScript Errors", stats.issue_js_errors || 0],
      ["Any Page/SSL Error", stats.issue_page_errors || 0],
      ["Low Performance Score (<50)", stats.issue_low_performance || 0],
      ["Slow LCP", stats.issue_slow_lcp || 0],
      ["Layout Shift", stats.issue_layout_shift || 0],
      ["High Blocking Time", stats.issue_blocking_time || 0],
      ["Accessibility Issues", stats.issue_accessibility || 0],
      ["SEO Issues", stats.issue_seo || 0],
      ["Partly Unchecked", stats.issue_partly_unchecked || 0],
    ]);

    els.loading.classList.add("hidden");
    els.page.classList.remove("hidden");
  } catch (err) {
    els.loading.classList.add("hidden");
    els.error.classList.remove("hidden");
    els.errorBody.textContent = err.message || "Unknown error.";
  }
}

loadStats();
