/**
 * Every value on this report comes from the real Lead record and the real
 * Config settings — nothing here is invented.
 *
 * CRITICAL GUARD: a lead whose has_website is still null ("not yet
 * checked" — the default for every LocationIQ-discovered lead) must NEVER
 * reach a prospect looking like a real audit. Generating findings for an
 * unassessed lead risks confidently telling a real business "you have no
 * website" when the truth is just "we haven't looked." This page refuses
 * to render a report at all in that case.
 */

function getLeadIdFromUrl() {
  const params = new URLSearchParams(window.location.search);
  const id = params.get("id");
  return id ? parseInt(id, 10) : null;
}

function formatDate(isoString) {
  if (!isoString) return "Not yet assessed";
  const d = new Date(isoString);
  return d.toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
}

function findIssueContaining(issues, keyword) {
  // Tool diagnostics never reach a prospect-facing report, so they are
  // filtered out before matching — a note saying a check "could not be
  // measured" must not be quoted as if it were a finding.
  const real = typeof realIssues === "function" ? realIssues(issues) : (issues || []);
  return real.find((i) => i.toLowerCase().includes(keyword.toLowerCase())) || null;
}

function buildFindings(lead) {
  if (!lead.has_website) {
    // has_website === false here specifically (never null — callers must
    // check for null separately and refuse to render before this point).
    return `
      <div class="report-finding">
        <div class="report-finding-head">
          <span class="finding-label">Website</span>
          <span class="report-finding-badge fail">Not Found</span>
        </div>
        <p>No website could be found for this business at the time of this audit. A modern, professional web presence is likely to have a meaningful impact for a business of this type.</p>
      </div>
    `;
  }

  const issues = typeof realIssues === "function" ? realIssues(lead.assessment_issues) : (lead.assessment_issues || []);
  const findings = Array.isArray(lead.assessment_findings) ? lead.assessment_findings : [];

  // This report is handed to the prospect, so a check that did not run must
  // read as "not measured" — never as a pass and never as a failure. The
  // tool's own diagnostics ("your API key…") never appear here at all.
  const badge = (value, measured) => {
    if (!measured) return `<span class="report-finding-badge fail">Not Measured</span>`;
    return `<span class="report-finding-badge ${value >= 50 ? "pass" : "fail"}">Score: ${value} / 100</span>`;
  };
  const has = (v) => v !== null && v !== undefined;

  const perfScore = lead.performance_score;
  const lcpFinding = findings.find((f) => f.id === "slow_lcp");
  const perfFinding = lcpFinding
    ? lcpFinding.detail
    : findIssueContaining(issues, "Largest Contentful Paint");
  const perfText = perfFinding
    ? perfFinding
    : !has(perfScore)
    ? "Performance data was not available for this site at the time of the audit."
    : perfScore >= 50
    ? "Page load performance is within an acceptable range."
    : `Mobile performance score ${perfScore} / 100 on Google's mobile test.`;

  const sslFinding = findings.find((f) => f.id === "no_ssl" || f.id === "not_https");
  const sslPass = lead.has_ssl === true;
  const sslBadge = `<span class="report-finding-badge ${has(lead.has_ssl) ? (sslPass ? "pass" : "fail") : "fail"}">${
    !has(lead.has_ssl) ? "Not Measured" : sslPass ? "Pass" : "Fail"
  }</span>`;
  const sslText = sslFinding
    ? sslFinding.detail
    : findIssueContaining(issues, "SSL") ||
      (sslPass
        ? "Site has a valid SSL certificate and serves traffic over HTTPS."
        : !has(lead.has_ssl)
        ? "The certificate could not be verified at the time of the audit, so nothing is being claimed about it."
        : "Site does not serve a valid SSL certificate.");

  // Mobile now comes from our own raw-HTML viewport check (has_viewport),
  // because Lighthouse no longer returns its viewport audit at all.
  const viewportFinding = findings.find((f) => f.id === "no_viewport");
  const mobileMeasured = has(lead.has_viewport);
  const mobilePass = lead.has_viewport === true;
  const mobileBadge = `<span class="report-finding-badge ${mobileMeasured ? (mobilePass ? "pass" : "fail") : "fail"}">${
    !mobileMeasured ? "Not Measured" : mobilePass ? "Pass" : "Fail"
  }</span>`;
  const mobileText = viewportFinding
    ? viewportFinding.detail
    : findIssueContaining(issues, "viewport") ||
      (!mobileMeasured
        ? "The mobile viewport tag could not be read at the time of the audit, so nothing is being claimed about it."
        : mobilePass
        ? "Site declares a mobile viewport, so phones display it at the right scale."
        : "Site has no mobile viewport tag, so phones show a shrunken desktop page.");

  return `
    <div class="report-finding">
      <div class="report-finding-head">
        <span class="finding-label">Performance</span>
        ${badge(has(perfScore) ? perfScore : 0, has(perfScore))}
      </div>
      <p>${escapeHtml(perfText)}</p>
    </div>
    <div class="report-finding">
      <div class="report-finding-head">
        <span class="finding-label">Accessibility</span>
        ${badge(has(lead.accessibility_score) ? lead.accessibility_score : 0, has(lead.accessibility_score))}
      </div>
      <p>${escapeHtml(
        (findings.find((f) => f.category === "accessibility") || {}).detail ||
          (has(lead.accessibility_score)
            ? lead.accessibility_score >= 50
              ? "The page passes most of Google's accessibility checks."
              : "Google's accessibility checks found problems that make the site harder to use for visitors relying on assistive technology."
            : "This check could not be completed at the time of the audit.")
      )}</p>
    </div>
    <div class="report-finding">
      <div class="report-finding-head">
        <span class="finding-label">Search Engine Optimisation</span>
        ${badge(has(lead.seo_score) ? lead.seo_score : 0, has(lead.seo_score))}
      </div>
      <p>${escapeHtml(
        (findings.find((f) => f.category === "seo") || {}).detail ||
          (has(lead.seo_score)
            ? lead.seo_score >= 50
              ? "The page has the basic information search engines need to list it."
              : "The page is missing information search engines use to list it in results."
            : "This check could not be completed at the time of the audit.")
      )}</p>
    </div>
    <div class="report-finding">
      <div class="report-finding-head">
        <span class="finding-label">Security (SSL)</span>
        ${sslBadge}
      </div>
      <p>${escapeHtml(sslText)}</p>
    </div>
    <div class="report-finding">
      <div class="report-finding-head">
        <span class="finding-label">Mobile Usability</span>
        ${mobileBadge}
      </div>
      <p>${escapeHtml(mobileText)}</p>
    </div>
  `;
}

function buildSummary(lead) {
  if (!lead.has_website) {
    return `This business does not currently have a website. Establishing a professional web presence would be a meaningful first step toward reaching customers online.`;
  }

  const findings = Array.isArray(lead.assessment_findings) ? lead.assessment_findings : [];
  const toolNotes = Array.isArray(lead.assessment_tool_notes) ? lead.assessment_tool_notes : [];

  // Named from real findings where we have them; otherwise from the category
  // scores, which are equally real measurements.
  const problems = [];
  const hasFinding = (id) => findings.some((f) => f.id === id);
  const hasCategory = (name) => findings.some((f) => f.category === name);

  if (
    hasCategory("performance") ||
    (lead.performance_score !== null &&
      lead.performance_score !== undefined &&
      lead.performance_score < 50)
  ) {
    problems.push("page load performance");
  }
  if (hasFinding("no_ssl") || hasFinding("not_https") || lead.has_ssl === false) {
    problems.push("SSL/security configuration");
  }
  if (hasFinding("no_viewport") || lead.has_viewport === false) {
    problems.push("mobile usability");
  }
  if (hasCategory("accessibility")) {
    problems.push("accessibility");
  }
  if (hasCategory("seo")) {
    problems.push("search engine basics");
  }
  if (hasFinding("page_error") || hasFinding("js_errors")) {
    problems.push("errors on the page");
  }

  if (problems.length === 0) {
    // Only claim the site is fine if the checks actually ran. Otherwise say
    // plainly that the audit was incomplete — this page is read by the
    // prospect, so an unmeasured site must not be described as healthy.
    if (toolNotes.length > 0) {
      return `Only part of this audit could be completed, so this report does not draw a conclusion about the site's technical health. The checks that did run are listed above, each marked as measured or not measured.`;
    }
    return `This site performs well against the criteria checked in this audit. No significant technical issues were identified at this time.`;
  }

  const problemList =
    problems.length === 1
      ? problems[0]
      : problems.slice(0, -1).join(", ") + " and " + problems[problems.length - 1];

  return `This audit identified issues with ${problemList} on the current site. Addressing ${
    problems.length > 1 ? "these areas" : "this"
  } would likely improve both visitor experience and search engine performance.`;
}

function setupScreenshot(lead) {
  const wrap = document.getElementById("reportScreenshotWrap");
  const img = document.getElementById("reportScreenshot");
  const link = document.getElementById("reportScreenshotLink");
  const toggleLabel = document.getElementById("screenshotToggleLabel");
  const toggle = document.getElementById("includeScreenshotToggle");

  if (!lead.has_screenshot) return; // nothing stored — section simply stays hidden

  const hideAll = () => {
    wrap.classList.add("hidden");
    toggleLabel.classList.add("hidden");
  };

  // If the image fails to load for any reason, don't leave a broken-image
  // icon sitting in a document headed for a prospect.
  img.addEventListener("error", hideAll);
  img.addEventListener("load", () => {
    wrap.classList.remove("hidden");
    toggleLabel.classList.remove("hidden");
  });

  // ?v=<assessed_at> makes the URL change on every reassessment, so a
  // browser can never show a stale screenshot from an earlier assessment.
  const screenshotUrl = `/api/leads/${lead.id}/screenshot?v=${encodeURIComponent(lead.assessed_at || "")}`;
  img.src = screenshotUrl;
  if (link) link.href = screenshotUrl;

  // The screenshot is whatever Google's test run saw — if a site blocks
  // that bot or serves an error page, that's what it shows. This lets a
  // human drop it before printing rather than send something misleading.
  toggle.addEventListener("change", () => {
    wrap.classList.toggle("hidden", !toggle.checked);
  });
}

async function loadReport() {
  const leadId = getLeadIdFromUrl();
  const loadingEl = document.getElementById("reportLoading");
  const errorEl = document.getElementById("reportError");
  const notAssessedEl = document.getElementById("reportNotAssessed");
  const wrapEl = document.getElementById("reportWrap");

  if (!leadId) {
    loadingEl.classList.add("hidden");
    errorEl.textContent = "No lead ID provided in the URL (expected report.html?id=123).";
    errorEl.classList.remove("hidden");
    return;
  }

  try {
    const [lead, config] = await Promise.all([Api.getLead(leadId), Api.getConfig()]);

    // THE GUARD. has_website === null means "not yet checked" — refuse to
    // render anything that could look like a real finding to a prospect.
    if (lead.has_website === null || lead.has_website === undefined) {
      loadingEl.classList.add("hidden");
      notAssessedEl.classList.remove("hidden");
      return;
    }

    document.getElementById("companyName").textContent = lead.company_name;
    document.getElementById("senderName").textContent = config.sender_name || "(sender name not set in Config)";
    // Your own business name is optional. When Config has none, hide the row
    // rather than print an empty label or an invented name.
    const businessRow = document.getElementById("preparedByBusinessRow");
    const businessNameEl = document.getElementById("businessName");
    if (config.business_name) {
      businessNameEl.textContent = config.business_name;
      businessRow.classList.remove("hidden");
    } else {
      businessRow.classList.add("hidden");
    }
    document.getElementById("auditDate").textContent = formatDate(lead.assessed_at || new Date().toISOString());
    document.getElementById("websiteUrl").textContent = lead.website_url || "No website found";
    document.getElementById("overviewDate").textContent = `Audit conducted on ${formatDate(
      lead.assessed_at || new Date().toISOString()
    )}`;

    document.getElementById("findingsContainer").innerHTML = buildFindings(lead);
    setupScreenshot(lead);
    document.getElementById("summaryText").value = buildSummary(lead);

    document.getElementById("footerSenderName").textContent =
      config.sender_name || "(sender name not set — add it in Config)";
    document.getElementById("footerSenderAddress").textContent = config.sender_physical_address || "";
    document.getElementById("footerContactEmail").textContent =
      config.contact_email || "(contact email not set in Config)";

    loadingEl.classList.add("hidden");
    wrapEl.classList.remove("hidden");
  } catch (err) {
    loadingEl.classList.add("hidden");
    errorEl.textContent = err.message || "Could not load this report.";
    errorEl.classList.remove("hidden");
  }
}

document.getElementById("printBtn")?.addEventListener("click", () => window.print());

loadReport();
