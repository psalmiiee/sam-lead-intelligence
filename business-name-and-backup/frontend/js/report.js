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
  if (!issues) return null;
  return issues.find((i) => i.toLowerCase().includes(keyword.toLowerCase())) || null;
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

  const issues = lead.assessment_issues || [];

  const perfScore = lead.performance_score;
  const perfBadge =
    perfScore === null || perfScore === undefined
      ? `<span class="report-finding-badge fail">Not Measured</span>`
      : `<span class="report-finding-badge ${perfScore >= 50 ? "pass" : "fail"}">Score: ${perfScore} / 100</span>`;
  // "PageSpeed …" issues are the tool's own diagnostics ("…your API key…"),
  // not findings about this business, and this report goes to the prospect.
  // Only a real measurement belongs here (CLAUDE.md section 5, rule 3).
  let perfFinding = findIssueContaining(issues, "Largest Contentful Paint");
  if (!perfFinding) {
    if (perfScore === null || perfScore === undefined) {
      perfFinding = "Performance data was not available for this site at the time of the audit.";
    } else if (perfScore >= 50) {
      perfFinding = "Page load performance is within an acceptable range.";
    } else {
      perfFinding = `Mobile performance score ${perfScore} / 100 on Google's mobile test.`;
    }
  }

  const sslPass = lead.has_ssl === true;
  const sslBadge = `<span class="report-finding-badge ${sslPass ? "pass" : "fail"}">${
    lead.has_ssl === null ? "Unknown" : sslPass ? "Pass" : "Fail"
  }</span>`;
  const sslFinding =
    findIssueContaining(issues, "SSL") ||
    (sslPass ? "Site has a valid SSL certificate and serves traffic over HTTPS." : "SSL status could not be determined.");

  const mobilePass = lead.mobile_friendly === true;
  const mobileBadge = `<span class="report-finding-badge ${mobilePass ? "pass" : "fail"}">${
    lead.mobile_friendly === null ? "Unknown" : mobilePass ? "Pass" : "Fail"
  }</span>`;
  const mobileFinding =
    findIssueContaining(issues, "mobile") ||
    findIssueContaining(issues, "viewport") ||
    (mobilePass
      ? "Site renders correctly on mobile devices."
      : "Mobile usability status could not be determined.");

  return `
    <div class="report-finding">
      <div class="report-finding-head">
        <span class="finding-label">Performance</span>
        ${perfBadge}
      </div>
      <p>${escapeHtml(perfFinding)}</p>
    </div>
    <div class="report-finding">
      <div class="report-finding-head">
        <span class="finding-label">Security (SSL)</span>
        ${sslBadge}
      </div>
      <p>${escapeHtml(sslFinding)}</p>
    </div>
    <div class="report-finding">
      <div class="report-finding-head">
        <span class="finding-label">Mobile Usability</span>
        ${mobileBadge}
      </div>
      <p>${escapeHtml(mobileFinding)}</p>
    </div>
  `;
}

function buildSummary(lead) {
  if (!lead.has_website) {
    return `This business does not currently have a website. Establishing a professional web presence would be a meaningful first step toward reaching customers online.`;
  }

  const problems = [];
  if (lead.performance_score !== null && lead.performance_score !== undefined && lead.performance_score < 50) {
    problems.push("page load performance");
  }
  if (lead.has_ssl === false) {
    problems.push("SSL/security configuration");
  }
  if (lead.mobile_friendly === false) {
    problems.push("mobile usability");
  }

  if (problems.length === 0) {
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
  img.src = `/api/leads/${lead.id}/screenshot?v=${encodeURIComponent(lead.assessed_at || "")}`;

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
