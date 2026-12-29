const params = new URLSearchParams(window.location.search);
const leadId = params.get("id");

let currentLead = null;

const els = {
  loading: document.getElementById("detailLoading"),
  error: document.getElementById("detailError"),
  errorBody: document.getElementById("detailErrorBody"),
  content: document.getElementById("detailContent"),

  companyName: document.getElementById("companyName"),
  companyMeta: document.getElementById("companyMeta"),
  scoreIndicator: document.getElementById("scoreIndicator"),
  statusBadge: document.getElementById("statusBadge"),
  statusSelect: document.getElementById("statusSelect"),
  viewReportLink: document.getElementById("viewReportLink"),
  proposalLink: document.getElementById("proposalLink"),
  suppressBtn: document.getElementById("suppressBtn"),

  companyAddress: document.getElementById("companyAddress"),
  companyPhone: document.getElementById("companyPhone"),
  websiteUrlInput: document.getElementById("websiteUrlInput"),
  reassessBtn: document.getElementById("reassessBtn"),
  searchWebLink: document.getElementById("searchWebLink"),
  searchMapsLink: document.getElementById("searchMapsLink"),
  confirmNoWebsiteBtn: document.getElementById("confirmNoWebsiteBtn"),

  assessmentContent: document.getElementById("assessmentContent"),
  scoreFactors: document.getElementById("scoreFactors"),

  leadNotes: document.getElementById("leadNotes"),
  saveNotesBtn: document.getElementById("saveNotesBtn"),

  dmName: document.getElementById("dmName"),
  dmTitle: document.getElementById("dmTitle"),
  dmEmail: document.getElementById("dmEmail"),
  linkedinSearchLink: document.getElementById("linkedinSearchLink"),
  saveDmBtn: document.getElementById("saveDmBtn"),

  socialRows: document.getElementById("socialRows"),

  activityRows: document.getElementById("activityRows"),

  fixesContent: document.getElementById("fixesContent"),
  showFixesBtn: document.getElementById("showFixesBtn"),
  hideFixesBtn: document.getElementById("hideFixesBtn"),
  copyFixesBtn: document.getElementById("copyFixesBtn"),
  generateManifestBtn: document.getElementById("generateManifestBtn"),
  hideManifestBtn: document.getElementById("hideManifestBtn"),
  manifestContent: document.getElementById("manifestContent"),
  backToFixesBtn: document.getElementById("backToFixesBtn"),
  emailAppBtn: document.getElementById("emailAppBtn"),
  activityEmptyState: document.getElementById("activityEmptyState"),

  outcomeSelect: document.getElementById("outcomeSelect"),
  dealValueInput: document.getElementById("dealValueInput"),
  dealCurrencyInput: document.getElementById("dealCurrencyInput"),
  outcomeNote: document.getElementById("outcomeNote"),
  saveOutcomeBtn: document.getElementById("saveOutcomeBtn"),

  draftOutreachBtn: document.getElementById("draftOutreachBtn"),
  outreachSubject: document.getElementById("outreachSubject"),
  outreachBody: document.getElementById("outreachBody"),
  copyDraftBtn: document.getElementById("copyDraftBtn"),
  markSentBtn: document.getElementById("markSentBtn"),
};

function renderAssessment(lead) {
  if (lead.has_website === null || lead.has_website === undefined) {
    els.assessmentContent.innerHTML = `
      <div class="assessment-not-checked">
        <strong style="color: var(--text-primary);">Not checked yet</strong>
        <span>This data source doesn't report websites. Search for one with the links in the Verify row above: if you find a site, paste its address into the Website field and click "Re-run Assessment". If you've looked properly and there really isn't one, click "Confirm: no website" instead — that's a confirmation, so it's a button of its own rather than an empty field.</span>
      </div>
    `;
    return;
  }

  if (lead.has_website === false) {
    els.assessmentContent.innerHTML = `
      <div class="finding critical">Confirmed: no website found for this business.</div>
    `;
    return;
  }

  const scoreCell = (value) =>
    value === null || value === undefined ? "Not measured" : `${value}/100`;

  // Google's four own scores. "Not measured" is used rather than 0 — Google
  // returning nothing is not a measurement of zero.
  const rows = [
    { label: "Performance", value: scoreCell(lead.performance_score) },
    { label: "Accessibility", value: scoreCell(lead.accessibility_score) },
    { label: "Best practices", value: scoreCell(lead.best_practices_score) },
    { label: "SEO", value: scoreCell(lead.seo_score) },
    {
      label: "Mobile viewport tag",
      value:
        lead.has_viewport === null || lead.has_viewport === undefined
          ? "Not measured"
          : lead.has_viewport
          ? "Present"
          : "Missing",
    },
    {
      label: "SSL certificate",
      value: lead.has_ssl === null || lead.has_ssl === undefined ? "Could not verify" : lead.has_ssl ? "Valid" : "Missing / Invalid",
    },
    { label: "Last assessed", value: lead.assessed_at ? new Date(lead.assessed_at).toLocaleString() : "Never" },
  ];

  const rowsHtml = rows.map((r) => `<div class="data-row"><span class="data-label">${r.label}</span><span class="data-value">${escapeHtml(r.value)}</span></div>`).join("");

  // Real findings only. If findings are absent (old data), fall back to the
  // stored strings so historical leads still show what was found.
  const findings = Array.isArray(lead.assessment_findings) ? lead.assessment_findings : [];
  const findingsHtml = findings.length
    ? findings
        .map(
          (f) =>
            `<div class="finding finding-${escapeHtml(f.severity || "medium")}"><strong>${escapeHtml(f.label || "Finding")}</strong> ${escapeHtml(f.detail || "")}</div>`
        )
        .join("")
    : (lead.assessment_issues || []).map((issue) => `<div class="finding">${escapeHtml(issue)}</div>`).join("");

  // Checks that did NOT happen. Kept visually separate from findings, because
  // "we could not test this" must never read as "this is fine" or as a problem.
  const toolNotes = Array.isArray(lead.assessment_tool_notes) ? lead.assessment_tool_notes : [];
  const toolNotesHtml = toolNotes.length
    ? `<div class="assessment-not-checked" style="margin-top:0.75rem;">
         <strong style="color: var(--text-primary);">Not checked this run — not a finding</strong>
         <span>${toolNotes.map((n) => escapeHtml(n)).join(" ")}</span>
       </div>`
    : "";

  const findingsShell = findings.length
    ? findingsHtml
    : `<div class="finding">No confirmed problems found by the checks that ran.</div>`;

  // Shown here so you can sanity-check it BEFORE it goes in a client report —
  // if a site blocked Google's test bot, this is where you'd notice.
  const screenshotUrl = lead.has_screenshot
    ? `/api/leads/${lead.id}/screenshot?v=${encodeURIComponent(lead.assessed_at || "")}`
    : "";
  const screenshotHtml = lead.has_screenshot
    ? `<div style="margin-top:0.75rem;">
         <a href="${escapeHtml(screenshotUrl)}" target="_blank" rel="noopener noreferrer" title="Open full screenshot in a new tab">
           <img src="${escapeHtml(screenshotUrl)}"
                alt="Mobile view captured during the last assessment"
                style="max-width:200px; width:100%; height:auto; border:1px solid var(--hairline); border-radius:var(--radius-sm); display:block; cursor:pointer;" />
         </a>
         <div style="color:var(--text-muted); font-size:0.6875rem; margin-top:0.25rem;">Mobile view from the last assessment. Click to open full size and check it before including it in a report.</div>
       </div>`
    : "";

  els.assessmentContent.innerHTML = rowsHtml + findingsShell + toolNotesHtml + screenshotHtml;
}

function renderScoreFactors(lead) {
  if (lead.lead_score === null || lead.lead_score === undefined || !lead.score_factors) {
    // Distinguish "assessed but Google returned nothing" from "never assessed".
    const assessed = !!lead.assessed_at && lead.has_website === true;
    els.scoreFactors.innerHTML = assessed
      ? `<div class="finding">Not scored — Google returned no category scores for this site, so there is nothing to measure. Re-run the assessment.</div>`
      : `<div class="finding">Not scored yet — run an assessment first.</div>`;
    return;
  }

  const coverage = lead.score_coverage;
  const coverageLine =
    coverage === null || coverage === undefined
      ? ""
      : `<div class="data-row"><span class="data-label">Categories measured</span><span class="data-value">${coverage} of 4</span></div>`;

  // points can be null for explanatory rows (e.g. a low-coverage warning), so
  // it must not render as "+null".
  els.scoreFactors.innerHTML = lead.score_factors
    .map((f) => {
      const right =
        f.points === null || f.points === undefined ? "" : `${f.points > 0 ? "+" : ""}${f.points}`;
      return `<div class="data-row"><span class="data-label">${escapeHtml(f.reason)}</span><span class="data-value">${escapeHtml(right)}</span></div>`;
    })
    .join("") + coverageLine;
}

function renderScoreIndicator(lead) {
  if (lead.lead_score === null || lead.lead_score === undefined || !lead.lead_score_tier) {
    els.scoreIndicator.innerHTML = `<span class="score-indicator tier-unscored"><span class="pip"></span>Not scored</span>`;
    return;
  }
  const tierClass = scoreTierClass(lead.lead_score_tier);
  els.scoreIndicator.innerHTML = `<span class="score-indicator ${tierClass}"><span class="pip"></span>${lead.lead_score} / 100</span>`;
}

function renderSocial(lead) {
  const profiles = lead.social_profiles || {};
  const platforms = ["linkedin", "facebook", "instagram", "twitter"];
  els.socialRows.innerHTML = platforms
    .map((p) => {
      const url = profiles[p];
      const label = p.charAt(0).toUpperCase() + p.slice(1);
      return `
        <div class="social-row">
          <span>${label}</span>
          ${url ? `<a href="${escapeHtml(url)}" target="_blank">${escapeHtml(url)}</a>` : `<span class="not-present">Not present</span>`}
        </div>`;
    })
    .join("");
}

function renderOutcome(lead) {
  els.outcomeSelect.value = lead.deal_outcome || "";
  els.dealValueInput.value =
    lead.deal_value === null || lead.deal_value === undefined ? "" : String(lead.deal_value);
  els.dealCurrencyInput.value = lead.deal_currency || "";

  // The note states what the saved figures actually add up to. Saying it in
  // the UI, rather than only on the Stats page, means a value typed without
  // a currency can't sit there looking like a finished number.
  const hasValue = lead.deal_value !== null && lead.deal_value !== undefined;
  const hasCurrency = Boolean(lead.deal_currency);
  let note = "";
  if (hasValue && !hasCurrency) {
    note =
      "This value isn't counted in any total yet — it has no currency. Add a 3-letter code (EUR, USD, GBP...) and save.";
  } else if (hasCurrency && !hasValue) {
    note = "A currency is set but there's no amount yet, so nothing is added to any total.";
  } else if (hasValue && hasCurrency) {
    note = `Saved: ${lead.deal_value} ${lead.deal_currency}. Only "Won" deals count toward any total.`;
  } else if (lead.deal_outcome === "Won") {
    note = "Marked Won but no value entered — this won't appear in any deal-value total until you add one.";
  } else {
    note = "No outcome recorded yet.";
  }
  if (lead.deal_outcome_at) {
    note += ` Outcome last set ${new Date(lead.deal_outcome_at).toLocaleString()}.`;
  }
  els.outcomeNote.textContent = note;
}

function renderLead(lead) {
  currentLead = lead;

  els.companyName.textContent = lead.company_name;
  els.companyMeta.textContent = `${lead.country} · ${lead.industry || "—"} · Lead #${String(lead.id).padStart(4, "0")}`;
  els.companyAddress.textContent = lead.address || "—";
  els.companyPhone.textContent = lead.phone || "—";
  els.websiteUrlInput.value = lead.website_url || "";

  // Plain searches in a new tab — the tool itself never guesses "no website",
  // so checking by hand has to be quick enough that it actually gets done.
  const searchLinks = buildSearchLinks(lead);
  els.searchWebLink.href = searchLinks.web;
  els.searchMapsLink.href = searchLinks.maps;

  // Two proposals, one rule each: a confirmed "no website" lead gets the first
  // site, and a lead with a site gets the rebuild only when a defect was
  // measured on it. proposalEligibility() owns both rules, so the button and
  // the proposal page can never disagree. Never for a do-not-contact lead.
  const canPropose =
    typeof proposalEligibility === "function" ? proposalEligibility(lead).ok : false;
  els.proposalLink.href = `proposal.html?id=${lead.id}`;
  els.proposalLink.classList.toggle("hidden", !canPropose);

  renderScoreIndicator(lead);
  els.statusBadge.textContent = lead.status;
  els.statusBadge.className = `status-badge ${statusBadgeClass(lead.status)}`;
  els.statusSelect.value = lead.status;

  renderAssessment(lead);
  renderScoreFactors(lead);
  renderSocial(lead);

  const dm = lead.decision_makers && lead.decision_makers[0];
  els.dmName.value = dm?.name || "";
  els.dmTitle.value = dm?.title || "";
  els.dmEmail.value = dm?.email || "";
  els.linkedinSearchLink.href = dm?.linkedin_search_url || "#";

  els.outreachSubject.value = lead.outreach_email_subject || "";
  els.outreachBody.value = lead.outreach_email_body || "";
  els.leadNotes.value = lead.notes || "";
  renderOutcome(lead);
  renderFixes(lead);
}

function formatActivityDate(isoString) {
  if (!isoString) return "";
  return new Date(isoString).toLocaleString();
}

async function loadActivity() {
  try {
    const activity = await Api.getLeadActivity(leadId);
    if (activity.length === 0) {
      els.activityEmptyState.classList.remove("hidden");
      els.activityRows.innerHTML = "";
      return;
    }
    els.activityEmptyState.classList.add("hidden");
    els.activityRows.innerHTML = activity
      .map(
        (entry) => `
      <div class="count-row">
        <span>${escapeHtml(entry.description)}</span>
        <span class="mono" style="color: var(--text-muted); font-size: 0.75rem;">${formatActivityDate(entry.created_at)}</span>
      </div>`
      )
      .join("");
  } catch (err) {
    // Non-fatal — the rest of the page still works even if activity fails to load.
  }
}

async function loadLead() {
  if (!leadId) {
    els.loading.classList.add("hidden");
    els.error.classList.remove("hidden");
    els.errorBody.textContent = "No lead ID provided in the URL.";
    return;
  }
  try {
    currentLead = await Api.getLead(leadId);
    renderLead(currentLead);
    els.loading.classList.add("hidden");
    els.content.classList.remove("hidden");
  } catch (err) {
    els.loading.classList.add("hidden");
    els.error.classList.remove("hidden");
    els.errorBody.textContent = err.message || "Unknown error.";
  }
}

async function handleReassess() {
  const newUrl = els.websiteUrlInput.value.trim();
  // A blank field used to be read as "confirm there is no website", so a
  // half-finished click could turn an unchecked business into a confirmed
  // "no website" one. That confirmation now has its own button in the Verify
  // row, so a blank Re-run is refused instead of being read as one.
  if (!newUrl) {
    showToast(
      "Enter the website address to check — or click Confirm: no website if you've searched and there really isn't one."
    );
    return;
  }
  els.reassessBtn.disabled = true;
  els.reassessBtn.textContent = "Checking...";
  try {
    if (newUrl !== (currentLead.website_url || "")) {
      currentLead = await Api.updateLead(leadId, { website_url: newUrl || null });
    }
    currentLead = await Api.reassessLead(leadId);
    renderLead(currentLead);
    await loadActivity();
    showToast(
      currentLead.has_website
        ? "Assessment complete — real findings below."
        : "Confirmed: no website on file for this business."
    );
  } catch (err) {
    showToast(err.message);
  } finally {
    els.reassessBtn.disabled = false;
    els.reassessBtn.textContent = "Re-run Assessment";
  }
}

async function handleConfirmNoWebsite() {
  const typed = els.websiteUrlInput.value.trim();
  // A URL in the field and "confirm there is no website" contradict each
  // other, so this refuses rather than quietly throwing away what was typed.
  if (typed) {
    showToast(
      "There's a website address in the field above — clear it first. To check that site, use Re-run Assessment instead."
    );
    return;
  }

  const message = currentLead.website_url
    ? `Confirm this business has no website?\n\nThat replaces the saved address (${currentLead.website_url}) with "no website" and records it as checked by hand. Do this only after searching for their site.`
    : "Confirm this business has no website?\n\nThis records it as checked by hand and lets you create a proposal. Do this only after searching for their site — the two search links above are there for that.";
  if (!confirm(message)) return;

  els.confirmNoWebsiteBtn.disabled = true;
  els.confirmNoWebsiteBtn.textContent = "Confirming...";
  try {
    if (currentLead.website_url) {
      // The check reads the SAVED url, so an old address has to go first —
      // otherwise this would just re-check the site we're about to deny exists.
      currentLead = await Api.updateLead(leadId, { website_url: null });
    }
    currentLead = await Api.reassessLead(leadId);
    renderLead(currentLead);
    await loadActivity();
    showToast(
      currentLead.has_website === false
        ? "Confirmed: no website. You can create a proposal now."
        : "The website check found a site at that address, so this lead is not marked as having none."
    );
  } catch (err) {
    showToast(err.message);
  } finally {
    els.confirmNoWebsiteBtn.disabled = false;
    els.confirmNoWebsiteBtn.textContent = "Confirm: no website";
  }
}

async function handleStatusChange() {
  try {
    currentLead = await Api.updateLead(leadId, { status: els.statusSelect.value });
    renderLead(currentLead);
    await loadActivity();
    showToast("Status updated.");
  } catch (err) {
    showToast(err.message);
  }
}

async function handleSuppress() {
  if (!confirm("Suppress this lead? It will be marked Not Interested and added to the do-not-contact list.")) return;
  try {
    currentLead = await Api.suppressLead(leadId);
    renderLead(currentLead);
    await loadActivity();
    showToast("Lead suppressed.");
  } catch (err) {
    showToast(err.message);
  }
}

async function handleSaveOutcome() {
  const rawValue = els.dealValueInput.value.trim();
  const rawCurrency = els.dealCurrencyInput.value.trim();

  let value = null;
  if (rawValue !== "") {
    value = Number(rawValue);
    // Refused here as well as on the server so the user gets an immediate,
    // specific message instead of a round-trip. A NaN reaching the database
    // would be stored as NULL and quietly lose the figure.
    if (!Number.isFinite(value)) {
      showToast("That deal value isn't a valid number.");
      return;
    }
    if (value < 0) {
      showToast("Deal value can't be negative.");
      return;
    }
  }

  let currency = null;
  if (rawCurrency !== "") {
    currency = rawCurrency.toUpperCase();
    if (currency.length !== 3 || !/^[A-Z]{3}$/.test(currency)) {
      showToast("Use a 3-letter currency code, e.g. EUR, USD, GBP, CHF, AED or AUD.");
      return;
    }
  }

  els.saveOutcomeBtn.disabled = true;
  els.saveOutcomeBtn.textContent = "Saving...";
  try {
    currentLead = await Api.updateLead(leadId, {
      deal_outcome: els.outcomeSelect.value || null,
      deal_value: value,
      deal_currency: currency,
    });
    renderLead(currentLead);
    await loadActivity();
    showToast("Outcome saved.");
  } catch (err) {
    showToast(err.message);
  } finally {
    els.saveOutcomeBtn.disabled = false;
    els.saveOutcomeBtn.textContent = "Save Outcome";
  }
}

async function handleSaveNotes() {
  try {
    currentLead = await Api.updateLead(leadId, { notes: els.leadNotes.value });
    showToast("Notes saved.");
  } catch (err) {
    showToast(err.message);
  }
}

async function handleSaveDm() {
  const dm = currentLead.decision_makers && currentLead.decision_makers[0];
  if (!dm) {
    showToast("No decision-maker record exists on this lead yet.");
    return;
  }
  try {
    currentLead = await Api.updateDecisionMaker(leadId, dm.id, {
      name: els.dmName.value.trim() || null,
      title: els.dmTitle.value.trim() || null,
      email: els.dmEmail.value.trim() || null,
    });
    renderLead(currentLead);
    showToast("Contact info saved.");
  } catch (err) {
    showToast(err.message);
  }
}

async function handleDraftOutreach() {
  try {
    currentLead = await Api.draftOutreach(leadId);
    renderLead(currentLead);
    await loadActivity();
    showToast("Draft generated.");
  } catch (err) {
    showToast(err.message);
  }
}

function handleCopyDraft() {
  navigator.clipboard.writeText(els.outreachBody.value).then(() => showToast("Copied to clipboard."));
}

async function handleMarkSent() {
  try {
    currentLead = await Api.updateLead(leadId, { status: "Contacted" });
    renderLead(currentLead);
    await loadActivity();
    showToast("Marked as sent — status set to Contacted.");
  } catch (err) {
    showToast(err.message);
  }
}

function renderFixes(lead) {
  const result = getRecommendedFixes(lead);
  els.fixesContent.innerHTML = fixesToHtml(result, escapeHtml);
  els.copyFixesBtn.classList.toggle("hidden", result.state !== "fixes");
  els.generateManifestBtn.classList.toggle("hidden", result.state !== "fixes" || lead.has_website !== true);
  // Buttons are controlled by toggleFixes/handleBackToFixes, not here
}

async function toggleFixes(show) {
  if (show) {
    renderFixes(currentLead);
    els.fixesContent.classList.remove("hidden");
    els.copyFixesBtn.classList.remove("hidden");
    els.generateManifestBtn.classList.remove("hidden");
    els.showFixesBtn.classList.add("hidden");
    els.hideFixesBtn.classList.remove("hidden");
  } else {
    els.fixesContent.classList.add("hidden");
    els.copyFixesBtn.classList.add("hidden");
    els.generateManifestBtn.classList.add("hidden");
    els.showFixesBtn.classList.remove("hidden");
    els.hideFixesBtn.classList.add("hidden");
  }
}

async function handleBackToFixes() {
  els.manifestContent.classList.add("hidden");
  const result = getRecommendedFixes(currentLead);
  renderFixes(currentLead);
  els.fixesContent.classList.remove("hidden");
  els.copyFixesBtn.classList.toggle("hidden", result.state !== "fixes");
  els.generateManifestBtn.classList.toggle("hidden", result.state !== "fixes" || currentLead.has_website !== true);
  els.showFixesBtn.classList.add("hidden");
  els.hideFixesBtn.classList.remove("hidden");
  els.backToFixesBtn.classList.add("hidden");
}

async function handleHideManifest() {
  els.manifestContent.classList.add("hidden");
  const result = getRecommendedFixes(currentLead);
  renderFixes(currentLead);
  els.fixesContent.classList.remove("hidden");
  els.copyFixesBtn.classList.toggle("hidden", result.state !== "fixes");
  els.generateManifestBtn.classList.toggle("hidden", result.state !== "fixes" || currentLead.has_website !== true);
  els.showFixesBtn.classList.add("hidden");
  els.hideFixesBtn.classList.remove("hidden");
  els.hideManifestBtn.classList.add("hidden");
  els.backToFixesBtn.classList.add("hidden");
}

async function handleGenerateManifest() {
  const platform = "all";
  try {
    els.generateManifestBtn.disabled = true;
    els.generateManifestBtn.textContent = "Generating...";
    const manifest = await Api.getRepairManifest(leadId, platform);
    renderManifest(manifest);
    els.fixesContent.classList.add("hidden");
    els.manifestContent.classList.remove("hidden");
    els.copyFixesBtn.classList.add("hidden");
    els.generateManifestBtn.classList.add("hidden");
    els.hideFixesBtn.classList.add("hidden");
    els.hideManifestBtn.classList.remove("hidden");
    els.backToFixesBtn.classList.remove("hidden");
    showToast("Repair manifest generated. Click the platform tabs to view.");
  } catch (err) {
    showToast(err.message);
  } finally {
    els.generateManifestBtn.disabled = false;
    els.generateManifestBtn.textContent = "Generate Repair Manifest";
  }
}

function renderManifest(manifest) {
  const { findings_summary, wordpress, static_site, cloudflare, nginx, apache } = manifest;

  let html = `
    <div class="manifest-header">
      <h4 style="margin:0 0 0.5rem;">Repair Manifest for ${manifest.business_name}</h4>
      <p style="color:var(--text-muted); font-size:0.75rem; margin:0 0 1rem;">
        Domain: ${manifest.domain || "N/A"} | ${manifest.findings_count} issues | Generated: ${new Date(manifest.generated_at).toLocaleString()}
      </p>
      <div class="manifest-tabs" style="display:flex; gap:0.25rem; margin-bottom:0.5rem; border-bottom:1px solid var(--hairline);">
        <button class="manifest-tab active" data-platform="wordpress">WordPress</button>
        <button class="manifest-tab" data-platform="static_site">Static Site</button>
        <button class="manifest-tab" data-platform="cloudflare">Cloudflare</button>
        <button class="manifest-tab" data-platform="nginx">Nginx</button>
        <button class="manifest-tab" data-platform="apache">Apache</button>
      </div>
      <div class="manifest-panels">
  `;

  html += `
    <div class="manifest-panel active" data-platform="wordpress">
      ${wordpress ? renderWordPressManifest(wordpress) : "<p style='color:var(--text-muted);'>No WordPress-specific actions.</p>"}
    </div>
  `;

  html += `
    <div class="manifest-panel" data-platform="static_site" style="display:none;">
      ${static_site ? renderStaticSiteManifest(static_site) : "<p style='color:var(--text-muted);'>No static site actions.</p>"}
    </div>
  `;

  html += `
    <div class="manifest-panel" data-platform="cloudflare" style="display:none;">
      ${cloudflare ? renderCloudflareManifest(cloudflare) : "<p style='color:var(--text-muted);'>No Cloudflare actions.</p>"}
    </div>
  `;

  html += `
    <div class="manifest-panel" data-platform="nginx" style="display:none;">
      ${nginx ? renderNginxManifest(nginx) : "<p style='color:var(--text-muted);'>No Nginx config.</p>"}
    </div>
  `;

  html += `
    <div class="manifest-panel" data-platform="apache" style="display:none;">
      ${apache ? renderApacheManifest(apache) : "<p style='color:var(--text-muted);'>No Apache config.</p>"}
    </div>
  `;

  html += `
      </div>
    </div>
  `;

  // The Back to Fixes button lives inside manifestContent, so a plain
  // innerHTML wipe would delete it. Replace only the content after it.
  const backBtn = document.getElementById("backToFixesBtn");
  const mount = document.createElement("div");
  mount.innerHTML = html;
  while (mount.firstChild) els.manifestContent.insertBefore(mount.firstChild, backBtn.nextSibling);

  els.manifestContent.querySelectorAll(".manifest-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      const platform = tab.dataset.platform;
      els.manifestContent.querySelectorAll(".manifest-tab").forEach((t) => t.classList.remove("active"));
      els.manifestContent.querySelectorAll(".manifest-panel").forEach((p) => p.style.display = "none");
      tab.classList.add("active");
      els.manifestContent.querySelector(`.manifest-panel[data-platform="${platform}"]`).style.display = "block";
    });
  });

  els.manifestContent.querySelectorAll(".manifest-copy-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const text = btn.dataset.text;
      navigator.clipboard.writeText(text).then(() => showToast("Copied to clipboard!"));
    });
  });
}

function renderWordPressManifest(wp) {
  if (!wp || !wp.actions || wp.actions.length === 0) return "<p style='color:var(--text-muted);'>No WordPress actions.</p>";

  let html = "";
  if (wp.plugins_needed && wp.plugins_needed.length) {
    html += `<div style="margin-bottom:1rem;"><strong>Recommended Plugins:</strong><ul style="margin:0.25rem 0 0.5rem 1.25rem;">`;
    wp.plugins_needed.forEach((p) => { html += `<li>${p}</li>`; });
    html += `</ul></div>`;
  }

  const byFinding = {};
  wp.actions.forEach((a) => {
    if (!byFinding[a.finding]) byFinding[a.finding] = [];
    byFinding[a.finding].push(a);
  });

  for (const [finding, actions] of Object.entries(byFinding)) {
    html += `<details open style="border:1px solid var(--hairline); border-radius:var(--radius-sm); margin-bottom:0.5rem; padding:0.5rem;">`;
    html += `<summary style="cursor:pointer; font-weight:600;">${finding.replace(/_/g, ' ')} (${actions.length} steps)</summary>`;
    actions.forEach((a) => {
      html += `<div style="margin:0.5rem 0; padding-left:0.75rem; border-left:2px solid var(--accent-primary);">`;
      html += `<div style="font-weight:600;">Step ${a.step}: ${a.description}</div>`;
      if (a.file) html += `<div style="font-size:0.75rem; color:var(--text-muted);">File: ${a.file}</div>`;
      if (a.command) {
        const cmdText = a.command;
        html += `<div style="font-family:monospace; font-size:0.75rem; background:var(--surface-3); padding:0.375rem; margin-top:0.25rem; border-radius:var(--radius-sm); position:relative;">${escapeHtml(cmdText)}`;
        html += `<button class="manifest-copy-btn" data-text="${escapeHtml(cmdText)}" style="position:absolute; right:0.5rem; top:0.5rem; font-size:0.625rem; padding:0.125rem 0.375rem;">Copy</button>`;
        html += `</div>`;
      }
      if (a.code_snippet) {
        const codeText = a.code_snippet;
        html += `<div style="font-family:monospace; font-size:0.75rem; background:var(--surface-3); padding:0.375rem; margin-top:0.25rem; border-radius:var(--radius-sm); position:relative;">${escapeHtml(codeText)}`;
        html += `<button class="manifest-copy-btn" data-text="${escapeHtml(codeText)}" style="position:absolute; right:0.5rem; top:0.5rem; font-size:0.625rem; padding:0.125rem 0.375rem;">Copy</button>`;
        html += `</div>`;
      }
      html += `</div>`;
    });
    html += `</details>`;
  }
  return html;
}

function renderStaticSiteManifest(site) {
  if (!site || !site.actions || site.actions.length === 0) return "<p style='color:var(--text-muted);'>No static site actions.</p>";

  let html = "";
  const byFinding = {};
  site.actions.forEach((a) => {
    if (!byFinding[a.finding]) byFinding[a.finding] = [];
    byFinding[a.finding].push(a);
  });

  for (const [finding, actions] of Object.entries(byFinding)) {
    html += `<details open style="border:1px solid var(--hairline); border-radius:var(--radius-sm); margin-bottom:0.5rem; padding:0.5rem;">`;
    html += `<summary style="cursor:pointer; font-weight:600;">${finding.replace(/_/g, ' ')} (${actions.length} steps)</summary>`;
    actions.forEach((a) => {
      html += `<div style="margin:0.5rem 0; padding-left:0.75rem; border-left:2px solid var(--accent-primary);">`;
      html += `<div style="font-weight:600;">Step ${a.step}: ${a.description}</div>`;
      if (a.file) html += `<div style="font-size:0.75rem; color:var(--text-muted);">File: ${a.file}</div>`;
      if (a.command) {
        const cmdText = a.command;
        html += `<div style="font-family:monospace; font-size:0.75rem; background:var(--surface-3); padding:0.375rem; margin-top:0.25rem; border-radius:var(--radius-sm); position:relative;">${escapeHtml(cmdText)}`;
        html += `<button class="manifest-copy-btn" data-text="${escapeHtml(cmdText)}" style="position:absolute; right:0.5rem; top:0.5rem; font-size:0.625rem; padding:0.125rem 0.375rem;">Copy</button>`;
        html += `</div>`;
      }
      if (a.code_snippet) {
        const codeText = a.code_snippet;
        html += `<div style="font-family:monospace; font-size:0.75rem; background:var(--surface-3); padding:0.375rem; margin-top:0.25rem; border-radius:var(--radius-sm); position:relative;">${escapeHtml(codeText)}`;
        html += `<button class="manifest-copy-btn" data-text="${escapeHtml(codeText)}" style="position:absolute; right:0.5rem; top:0.5rem; font-size:0.625rem; padding:0.125rem 0.375rem;">Copy</button>`;
        html += `</div>`;
      }
      html += `</div>`;
    });
    html += `</details>`;
  }
  return html;
}

function renderCloudflareManifest(cf) {
  if (!cf) return "<p style='color:var(--text-muted);'>No Cloudflare actions.</p>";

  let html = "";
  if (cf.dashboard_settings && cf.dashboard_settings.length) {
    html += `<div style="margin-bottom:1rem;"><strong>Dashboard Settings:</strong><ul style="margin:0.25rem 0 0.5rem 1.25rem;">`;
    cf.dashboard_settings.forEach((s) => {
      html += `<li>${s.setting} <button class="manifest-copy-btn" data-text="${escapeHtml(s.setting)}" style="font-size:0.625rem; padding:0.125rem 0.375rem; margin-left:0.5rem;">Copy</button></li>`;
    });
    html += `</ul></div>`;
  }
  if (cf.page_rules && cf.page_rules.length) {
    html += `<div><strong>Page Rules:</strong><ul style="margin:0.25rem 0 0.5rem 1.25rem;">`;
    cf.page_rules.forEach((r) => {
      html += `<li>${r.pattern} → ${r.actions.join(", ")}</li>`;
    });
    html += `</ul></div>`;
  }
  return html;
}

function renderNginxManifest(nginx) {
  if (!nginx || !nginx.snippets || nginx.snippets.length === 0) return "<p style='color:var(--text-muted);'>No Nginx config.</p>";

  let html = "";
  nginx.snippets.forEach((s) => {
    html += `<details open style="border:1px solid var(--hairline); border-radius:var(--radius-sm); margin-bottom:0.5rem; padding:0.5rem;">`;
    html += `<summary style="cursor:pointer; font-weight:600;">${s.name}: ${s.description}</summary>`;
    html += `<div style="font-size:0.75rem; color:var(--text-muted); margin-bottom:0.25rem;">Location: ${s.location}</div>`;
    const configText = s.config;
    html += `<div style="font-family:monospace; font-size:0.75rem; background:var(--surface-3); padding:0.5rem; border-radius:var(--radius-sm); position:relative; white-space:pre-wrap; overflow:auto; max-height:300px;">${escapeHtml(configText)}`;
    html += `<button class="manifest-copy-btn" data-text="${escapeHtml(configText)}" style="position:absolute; right:0.5rem; top:0.5rem; font-size:0.625rem; padding:0.125rem 0.375rem;">Copy</button>`;
    html += `</div>`;
    html += `</details>`;
  });
  return html;
}

function renderApacheManifest(apache) {
  if (!apache || !apache.snippets || apache.snippets.length === 0) return "<p style='color:var(--text-muted);'>No Apache config.</p>";

  let html = "";
  apache.snippets.forEach((s) => {
    html += `<details open style="border:1px solid var(--hairline); border-radius:var(--radius-sm); margin-bottom:0.5rem; padding:0.5rem;">`;
    html += `<summary style="cursor:pointer; font-weight:600;">${s.name}: ${s.description}</summary>`;
    html += `<div style="font-size:0.75rem; color:var(--text-muted); margin-bottom:0.25rem;">Location: ${s.location}</div>`;
    const configText = s.config;
    html += `<div style="font-family:monospace; font-size:0.75rem; background:var(--surface-3); padding:0.5rem; border-radius:var(--radius-sm); position:relative; white-space:pre-wrap; overflow:auto; max-height:300px;">${escapeHtml(configText)}`;
    html += `<button class="manifest-copy-btn" data-text="${escapeHtml(configText)}" style="position:absolute; right:0.5rem; top:0.5rem; font-size:0.625rem; padding:0.125rem 0.375rem;">Copy</button>`;
    html += `</div>`;
    html += `</details>`;
  });
  return html;
}

function handleCopyFixes() {
  const text = fixesToPlainText(currentLead, getRecommendedFixes(currentLead));
  navigator.clipboard
    .writeText(text)
    .then(() => showToast("Fix checklist copied to clipboard."))
    .catch(() => showToast("Couldn't copy to the clipboard."));
}

async function handleOpenEmailApp() {
  if (currentLead.suppressed) {
    showToast("This lead is suppressed (do-not-contact) — not opening an email.");
    return;
  }
  const subject = els.outreachSubject.value.trim();
  const body = els.outreachBody.value.trim();
  if (!subject || !body) {
    showToast("Generate a draft first.");
    return;
  }

  // Gmail's web compose, not a mailto: link — on this machine the mailto:
  // handler opens the Gmail desktop app, and the user wants the browser tab.
  const { url, bodyIncluded, recipientIncluded } = buildGmailComposeUrl(
    els.dmEmail.value,
    subject,
    body
  );

  if (!bodyIncluded) {
    // Gmail's compose window ignores a very long pre-filled address, and a
    // silently empty compose window is worse than one extra paste.
    let copied = false;
    try {
      await navigator.clipboard.writeText(body);
      copied = true;
    } catch (_) {
      /* reported in the toast below */
    }
    showToast(
      copied
        ? "Draft is too long to pass to Gmail, so it's copied to your clipboard — paste it into the compose window."
        : "Draft is too long to pass to Gmail — use Copy to Clipboard, then paste it in."
    );
  } else if (!recipientIncluded) {
    showToast("Opened a Gmail draft with no recipient — this lead has no valid email yet. Nothing is sent until you press Send.");
  } else {
    showToast("Opened a Gmail compose tab. Nothing is sent until you press Send — then click Mark Sent & Log.");
  }

  // A new tab, so the lead screen stays where it is. Opened from a click,
  // so the pop-up blocker allows it.
  window.open(url, "_blank", "noopener");
}

async function init() {
  await loadLead();
  await loadActivity();

  els.viewReportLink.href = `report.html?id=${leadId}`;
  els.statusSelect.addEventListener("change", handleStatusChange);
  els.suppressBtn.addEventListener("click", handleSuppress);
  els.reassessBtn.addEventListener("click", handleReassess);
  els.confirmNoWebsiteBtn.addEventListener("click", handleConfirmNoWebsite);
  els.saveDmBtn.addEventListener("click", handleSaveDm);
  els.saveNotesBtn.addEventListener("click", handleSaveNotes);
  els.saveOutcomeBtn.addEventListener("click", handleSaveOutcome);
  els.draftOutreachBtn.addEventListener("click", handleDraftOutreach);
  els.copyDraftBtn.addEventListener("click", handleCopyDraft);
  els.markSentBtn.addEventListener("click", handleMarkSent);
  els.copyFixesBtn.addEventListener("click", handleCopyFixes);
  els.generateManifestBtn.addEventListener("click", handleGenerateManifest);
  els.hideManifestBtn.addEventListener("click", handleHideManifest);
  els.emailAppBtn.addEventListener("click", handleOpenEmailApp);
  els.showFixesBtn.addEventListener("click", () => toggleFixes(true));
  els.hideFixesBtn.addEventListener("click", () => toggleFixes(false));
  els.backToFixesBtn.addEventListener("click", handleBackToFixes);
}

init();
