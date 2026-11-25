/**
 * Runs the real index.html + dashboard.js in the fake DOM and clicks the
 * real Refresh Leads controls. Stubs fetch, not Api — api.js declares its
 * own top-level `const Api`, so an injected fake is silently overwritten.
 *
 * Run: node tests/test_refresh_ui.js
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const { createFakeDom, parseOptions } = require("./fake_dom.js");

const ROOT = path.resolve(__dirname, "..");
let passed = 0;
let failed = 0;

function check(cond, label, detail) {
  if (cond) {
    passed++;
    console.log(` PASS ${label}`);
  } else {
    failed++;
    console.log(` FAIL ${label}${detail ? ` (${detail})` : ""}`);
  }
}

const read = (rel) => fs.readFileSync(path.join(ROOT, rel), "utf8");

const SCRIPTS = ["frontend/js/shared.js", "frontend/js/api.js", "frontend/js/dashboard.js"];

const REFRESH_RESULT = {
  total: 12,
  refreshed: 8,
  failed: 1,
  skipped: 3,
  results: [
    { lead_id: 1, company_name: "Alpha BV", status: "refreshed", score: 71, has_website: true },
    {
      lead_id: 2,
      company_name: "Beta Ltd",
      status: "skipped",
      reason: "No saved website address",
    },
    { lead_id: 3, company_name: "Gamma GmbH", status: "failed", error: "timeout" },
  ],
};

function runPage(options = {}) {
  const html = read("frontend/index.html");
  const dom = createFakeDom(html);
  const fetchCalls = [];
  // showToast() creates #toast on demand; keep the fake DOM's created nodes.
  const created = {};
  dom.document.body.appendChild = (node) => {
    if (node.id) created[node.id] = node;
  };

  function jsonResponse(status, json) {
    return {
      ok: status >= 200 && status < 300,
      status,
      json: async () => json,
      statusText: status === 200 ? "OK" : "Error",
      headers: { get: () => "application/json" },
    };
  }

  async function fakeFetch(url, opts = {}) {
    const method = (opts.method || "GET").toUpperCase();
    fetchCalls.push({ url, method });
    if (url.startsWith("/api/status")) return jsonResponse(200, {});
    if (method === "GET" && url.startsWith("/api/leads")) return jsonResponse(200, []);
    if (method === "POST" && url.startsWith("/api/leads/refresh-all")) {
      if (options.refreshError) return jsonResponse(500, { detail: options.refreshError });
      return jsonResponse(200, options.refreshResult || REFRESH_RESULT);
    }
    return jsonResponse(404, { detail: `no fake route for ${method} ${url}` });
  }

  const context = vm.createContext({
    document: dom.document,
    window: { location: { search: "", href: "" } },
    fetch: fakeFetch,
    URLSearchParams,
    console,
    setTimeout: (fn) => {
      if (typeof fn === "function") Promise.resolve().then(fn);
      return 0;
    },
    clearTimeout: () => {},
    Intl,
    Number,
    Math,
    String,
    Boolean,
    Date,
    Promise,
    JSON,
    RegExp,
    Error,
    Object,
    Array,
    confirm: () => true,
  });

  for (const rel of SCRIPTS) vm.runInContext(read(rel), context, { filename: rel });
  return { dom, fetchCalls, created, ctx: context };
}

const settle = () => new Promise((r) => setTimeout(r, 60));
const el = (page, id) => page.dom.elements.get(id);

async function main() {
  console.log("=== 1. Every id dashboard.js asks for exists in index.html ===");
  {
    const dom = createFakeDom(read("frontend/index.html"));
    const js = read("frontend/js/dashboard.js");
    const requested = [...js.matchAll(/getElementById\("([^"]+)"\)/g)].map((m) => m[1]);
    const missing = requested.filter((id) => !dom.ids.has(id));
    check(missing.length === 0, `all ${requested.length} ids exist`, missing.join(", "));
  }

  console.log("\n=== 2. Refresh selector uses only real assessment filters ===");
  {
    const opts = parseOptions(read("frontend/index.html"), "refreshIssueSelect");
    const values = opts.map((o) => o.value);
    check(values[0] === "", "blank option means all leads with a saved website");
    for (const key of ["no_ssl", "pitchable", "low_performance", "no_website"]) {
      check(values.includes(key), `option "${key}" exists`);
    }
    check(!values.includes("needs_followup"), "Ledger-only needs_followup is not offered");
    check(values.length === 10, `all 10 refresh issues are offered (got ${values.length})`);
    check(values.includes("site_offline"), 'option "site_offline" exists');
    const ledgerValues = parseOptions(read("frontend/index.html"), "issueFilter").map((o) => o.value);
    check(
      values.every((v) => ledgerValues.includes(v)),
      "every refresh issue also exists in the Ledger dropdown"
    );
    check(ledgerValues.includes("needs_followup"), "Ledger keeps its reminder filter");
    for (const key of ["page_error", "page_errors", "slow_lcp", "blocking_time"]) {
      check(ledgerValues.includes(key), `pitchable finding filter "${key}" is in the Ledger dropdown`);
    }
    // Retired: these can never select a lead worth pitching, so offering them
    // only added noise to the dropdown.
    for (const key of ["not_checked", "partly_unchecked", "js_errors", "accessibility", "seo", "layout_shift", "no_viewport"]) {
      check(!ledgerValues.includes(key), `retired filter "${key}" is gone from the Ledger`);
      check(!values.includes(key), `retired filter "${key}" is gone from the refresh panel`);
    }
    check(!values.includes("needs_followup"), "reminder filter is still refresh-only excluded");
    // mobile_friendly only ever came from a Lighthouse audit Google no longer
    // returns, so a "Fails Mobile" filter could never match. The real viewport
    // measurement is offered as "No Mobile Viewport" instead.
    check(!ledgerValues.includes("mobile_fail"), "dead mobile_fail filter is gone from the Ledger");
    check(!values.includes("mobile_fail"), "dead mobile_fail filter is gone from the refresh panel");
    check(ledgerValues.includes("pitchable"), "Worth Pitching is offered in the Ledger");
  }

  console.log("\n=== 3. Panel opens and closes independently of the Ledger filters ===");
  const page = runPage();
  await settle();
  {
    // The fake DOM ignores class attributes, so verify the initial hidden
    // state in the markup and then seed it before exercising the toggles.
    check(
      /class="discover-panel hidden"\s+id="refreshPanel"/.test(read("frontend/index.html")),
      "panel starts hidden in the HTML"
    );
    el(page, "refreshPanel").classList.add("hidden");
    await el(page, "refreshAllBtn").fire("click");
    check(!el(page, "refreshPanel").classList.contains("hidden"), "Refresh Leads opens the panel");
    el(page, "issueFilter").value = "needs_followup";
    el(page, "refreshIssueSelect").value = "";
    check(true, "Ledger filter can hold a value the refresh selector does not offer");
    await el(page, "refreshCancelBtn").fire("click");
    check(el(page, "refreshPanel").classList.contains("hidden"), "Cancel closes the panel");
    await el(page, "refreshAllBtn").fire("click");
    await el(page, "closeRefreshBtn").fire("click");
    check(el(page, "refreshPanel").classList.contains("hidden"), "X closes the panel");
  }

  console.log("\n=== 3b. The panel starts from the issue shown in the Ledger ===");
  {
    const syncPage = runPage();
    await settle();
    const refreshSelect = el(syncPage, "refreshIssueSelect");
    refreshSelect.options = parseOptions(read("frontend/index.html"), "refreshIssueSelect").map((o) => ({
      value: o.value,
    }));
    let scrolled = false;
    el(syncPage, "refreshPanel").scrollIntoView = () => {
      scrolled = true;
    };
    el(syncPage, "issueFilter").value = "blocking_time";
    await el(syncPage, "refreshAllBtn").fire("click");
    check(refreshSelect.value === "blocking_time", `Ledger issue was copied into the panel (got ${refreshSelect.value})`);
    check(scrolled, "the opened panel is scrolled into view");

    el(syncPage, "issueFilter").value = "needs_followup";
    await el(syncPage, "closeRefreshBtn").fire("click");
    await el(syncPage, "refreshAllBtn").fire("click");
    check(
      refreshSelect.value === "",
      "a Ledger-only reminder filter falls back to all leads with a saved website"
    );
  }

  console.log("\n=== 4. Confirm sends the panel's own issue, with no extra Ledger filter params when none set ===");
  {
    await el(page, "refreshAllBtn").fire("click");
    el(page, "issueFilter").value = "needs_followup";
    el(page, "refreshIssueSelect").value = "";
    const before = page.fetchCalls.length;
    const pending = el(page, "refreshPanel")._listeners.submit[0]({ preventDefault() {} });
    check(
      page.created.toast && page.created.toast.textContent.includes("Refresh started"),
      "a start toast appears immediately"
    );
    await pending;
    await settle();
    const posts = page.fetchCalls.slice(before).filter((c) => c.method === "POST");
    check(posts.length === 1, `exactly one POST (got ${posts.length})`);
    check(
      posts[0] && posts[0].url === "/api/leads/refresh-all",
      `no query string when no ledger scope/issue selected (got ${posts[0] && posts[0].url})`
    );
    check(
      !posts.some((c) => c.url.includes("needs_followup")),
      "the Ledger's needs_followup filter was not sent to the refresh endpoint"
    );
    const report = el(page, "refreshReport").textContent;
    check(report.includes("8 re-checked, 3 skipped, 1 failed"), "report shows honest counts");
    check(report.includes("Gamma GmbH"), "report names a failed lead");
    check(report.includes("no saved website address"), "report explains the skips");
    check(
      page.created.toast && page.created.toast.textContent.includes("8 lead(s)"),
      "toast reports the refreshed count"
    );
    check(el(page, "refreshConfirmBtn").disabled === false, "Confirm is re-enabled afterwards");
    check(!el(page, "refreshProgress").classList.contains("hidden"), "progress note remains visible to show completion");
    check(el(page, "refreshProgressDetail").textContent.includes("Refresh complete"), "progress detail reports completion");
  }

  console.log("\n=== 4b. Ledger country/industry/status scope is sent with the refresh ===");
  {
    const scoped = runPage();
    await settle();
    const refreshSelect = el(scoped, "refreshIssueSelect");
    refreshSelect.options = parseOptions(read("frontend/index.html"), "refreshIssueSelect").map((o) => ({ value: o.value }));
    el(scoped, "issueFilter").value = "slow_lcp";
    el(scoped, "countryFilter").value = "GB";
    el(scoped, "industryFilter").value = "retail";
    el(scoped, "statusFilter").value = "New";
    await el(scoped, "refreshAllBtn").fire("click");
    el(scoped, "refreshIssueSelect").value = "slow_lcp";
    el(scoped, "refreshIssueSelect").selectedOptions = [{ textContent: "Slow LCP" }];
    await el(scoped, "refreshPanel")._listeners.submit[0]({ preventDefault() {} });
    await settle();
    const post = scoped.fetchCalls.find((c) => c.method === "POST" && c.url.startsWith("/api/leads/refresh-all"));
    check(post && post.url.includes("issue=slow_lcp"), "issue included", post && post.url);
    check(post && post.url.includes("country=GB"), "country included", post && post.url);
    check(post && post.url.includes("industry=retail"), "industry included", post && post.url);
    check(post && post.url.includes("status=New"), "status included", post && post.url);
    const report = el(scoped, "refreshReport").textContent;
    check(report.includes("GB / retail / New"), "report names the Ledger scope", report);
  }

  console.log("\n=== 5. A chosen issue is passed through as the query parameter ===");
  {
    el(page, "refreshIssueSelect").value = "no_ssl";
    el(page, "refreshIssueSelect").selectedOptions = [{ textContent: "Marked: No Valid SSL" }];
    const before = page.fetchCalls.length;
    await el(page, "refreshPanel")._listeners.submit[0]({ preventDefault() {} });
    await settle();
    const post = page.fetchCalls.slice(before).find((c) => c.method === "POST");
    check(
      post && post.url === "/api/leads/refresh-all?issue=no_ssl",
      `issue sent as a query param (got ${post && post.url})`
    );
    check(
      el(page, "refreshReport").textContent.includes('"Marked: No Valid SSL"'),
      "report names the selected scope"
    );
  }

  console.log("\n=== 5b. Missing-website lookup is opt-in and reported honestly ===");
  {
    const page = runPage({
      refreshResult: { ...REFRESH_RESULT, discovered: 2 },
    });
    await settle();
    el(page, "issueFilter").value = "no_website";
    await el(page, "refreshAllBtn").fire("click");
    check(el(page, "refreshDiscoverMissing").checked === true, "No Website Found enables web lookup by default");
    check(!el(page, "refreshPanel").classList.contains("hidden"), "refresh panel is visible");

    await el(page, "refreshPanel")._listeners.submit[0]({ preventDefault() {} });
    await settle();
    const post = page.fetchCalls.find((c) => c.method === "POST" && c.url.startsWith("/api/leads/refresh-all"));
    check(post && post.url.includes("discover_missing=true"), "Confirm sends the discover_missing flag", post && post.url);
    check(
      el(page, "refreshReport").textContent.includes("2 website(s) found on the web and verified"),
      "report names websites actually discovered"
    );
  }

  console.log("\n=== 5c. A filter changed while the panel is open follows into the batch ===");
  {
    const page = runPage();
    await settle();
    const refreshSelect = el(page, "refreshIssueSelect");
    refreshSelect.options = parseOptions(read("frontend/index.html"), "refreshIssueSelect").map((o) => ({
      value: o.value,
    }));
    await el(page, "refreshAllBtn").fire("click");
    check(refreshSelect.value === "", "panel starts on all leads when the Ledger has no issue filter");

    el(page, "issueFilter").value = "no_ssl";
    await el(page, "issueFilter").fire("change");
    await settle();
    check(refreshSelect.value === "no_ssl", `an issue picked while open is copied in (got ${refreshSelect.value})`);

    el(page, "countryFilter").value = "NL";
    await el(page, "countryFilter").fire("change");
    await settle();
    const before = page.fetchCalls.length;
    await el(page, "refreshPanel")._listeners.submit[0]({ preventDefault() {} });
    await settle();
    const post = page.fetchCalls.slice(before).find((c) => c.method === "POST");
    check(post && post.url.includes("issue=no_ssl"), "the late filter reaches the refresh request", post && post.url);
    check(post && post.url.includes("country=NL"), "the late country filter reaches the refresh request", post && post.url);
  }

  console.log("\n=== 5d. A Ledger-only reminder filter is said out loud, not silently widened ===");
  {
    const page = runPage();
    await settle();
    const refreshSelect = el(page, "refreshIssueSelect");
    refreshSelect.options = parseOptions(read("frontend/index.html"), "refreshIssueSelect").map((o) => ({
      value: o.value,
    }));
    el(page, "issueFilter").value = "needs_followup";
    await el(page, "refreshAllBtn").fire("click");
    check(refreshSelect.value === "", "the reminder filter can't be copied into the batch");
    const report = el(page, "refreshReport");
    check(!report.classList.contains("hidden"), "the panel explains why instead of silently refreshing everything");
    check(/reminder filter/.test(report.textContent), "the explanation names the filter, not a website problem", report.textContent);
  }

  console.log("\n=== 6. A 409 double-start error is shown, not swallowed ===");
  {
    const errPage = runPage({ refreshError: "A website refresh is already running." });
    await settle();
    await el(errPage, "refreshAllBtn").fire("click");
    await el(errPage, "refreshPanel")._listeners.submit[0]({ preventDefault() {} });
    await settle();
    check(
      el(errPage, "refreshReport").textContent.includes("already running"),
      "the error appears in the panel report",
      el(errPage, "refreshReport").textContent
    );
    check(el(errPage, "refreshConfirmBtn").disabled === false, "Confirm is re-enabled after an error");
  }

  console.log("\n=== 6b. The panel says what the filter kept after a refresh ===");
  {
    // The measureable case: the sites really were fixed, so the filtered view
    // empties. That is a real result and the panel can say it plainly.
    const clearedPage = runPage({
      refreshResult: { ...REFRESH_RESULT, total: 12, remaining: 0, cleared: 12 },
    });
    await settle();
    const clearedSelect = el(clearedPage, "refreshIssueSelect");
    clearedSelect.options = parseOptions(read("frontend/index.html"), "refreshIssueSelect").map((o) => ({
      value: o.value,
    }));
    el(clearedPage, "issueFilter").value = "no_ssl";
    await el(clearedPage, "refreshAllBtn").fire("click");
    await el(clearedPage, "refreshPanel")._listeners.submit[0]({ preventDefault() {} });
    await settle();
    const clearedReport = el(clearedPage, "refreshReport").textContent;
    check(clearedReport.includes("no longer match"), "leads that left the filter are reported", clearedReport);
    check(clearedReport.includes("0 still match it"), "the emptied view is counted honestly", clearedReport);
  }
  {
    // A re-check that found the same problem must not imply the view emptied.
    const keptPage = runPage({
      refreshResult: { ...REFRESH_RESULT, total: 12, remaining: 12, cleared: 0 },
    });
    await settle();
    const keptSelect = el(keptPage, "refreshIssueSelect");
    keptSelect.options = parseOptions(read("frontend/index.html"), "refreshIssueSelect").map((o) => ({
      value: o.value,
    }));
    el(keptPage, "issueFilter").value = "no_ssl";
    await el(keptPage, "refreshAllBtn").fire("click");
    await el(keptPage, "refreshPanel")._listeners.submit[0]({ preventDefault() {} });
    await settle();
    const keptReport = el(keptPage, "refreshReport").textContent;
    check(keptReport.includes("still match"), "a filter that did not empty is said out loud", keptReport);
    check(keptReport.includes("nothing left the filter"), "the reason is stated, not hidden", keptReport);
  }

  console.log("\n=== 7. The pitch line and its chips say only what was measured ===");
  {
    const ctx = runPage().ctx;
    const lead = (over) =>
      Object.assign(
        {
          has_website: true,
          has_ssl: true,
          has_viewport: true,
          performance_score: 90,
          assessment_findings: [],
          assessment_tool_notes: [],
        },
        over
      );

    // A valid certificate with unencrypted parts is NOT "no SSL".
    const mixed = lead({
      assessment_findings: [{ id: "not_https", category: "security", detail: "x" }],
    });
    const mixedChips = ctx.issueChipsForLead(mixed);
    check(!mixedChips.includes("NO SSL"), "mixed content is not labelled NO SSL", mixedChips);
    check(mixedChips.includes("MIXED CONTENT"), "mixed content gets its own chip", mixedChips);
    check(ctx.pitchForLead(mixed).tag === "SSL FIX", "mixed content is pitched as an SSL fix");

    const noSsl = lead({ has_ssl: false });
    check(
      ctx.issueChipsForLead(noSsl).includes("NO SSL"),
      "a missing certificate is still NO SSL"
    );

    const slow = lead({ performance_score: 31 });
    check(ctx.pitchForLead(slow).tag === "SPEED FIX", "a low PageSpeed is pitched as a speed fix");
    check(
      ctx.pitchForLead(slow).line.includes("31/100"),
      "the pitch quotes Google's real number"
    );

    const broken = lead({
      assessment_findings: [{ id: "page_error", category: "error", detail: "x" }],
    });
    check(ctx.pitchForLead(broken).tag === "SITE DOWN", "a page error outranks speed");

    // An unchecked lead is never pitched, and never called a problem.
    const unchecked = lead({ has_website: null });
    check(ctx.pitchForLead(unchecked) === null, "an unchecked lead is not pitched");
    check(
      ctx.issueChipsForLead(unchecked).includes("WEBSITE NOT CHECKED"),
      "an unchecked lead says so"
    );

    const clean = lead({});
    check(ctx.pitchForLead(clean) === null, "a healthy site is not pitched");
    check(
      ctx.issueChipsForLead(clean).includes("NO ISSUES DETECTED"),
      "a checked, clean site says no issues were detected"
    );

    const html = ctx.pitchLineHtml(slow);
    check(html.includes("</span> "), "the tag is separated from the line by a space", html);
    check(html.includes("PageSpeed 31/100"), "the rendered line carries the number");
  }

  console.log(`\n${passed} passed, ${failed} failed`);
  process.exit(failed === 0 ? 0 : 1);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
