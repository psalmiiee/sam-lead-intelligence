/**
 * Runs the REAL frontend/js/lead-detail.js and stats.js in a fake DOM and
 * clicks the real Save Outcome button.
 *
 * This test was previously believed impossible because the handoff recorded
 * that Node.js was not installed. It is installed (v26.13.1), so the
 * simulated-browser run now actually happens.
 *
 * Two harness rules learned the hard way, both worth keeping:
 *
 *  1. Stub `fetch`, never inject a fake `Api`. api.js declares its own
 *     top-level `const Api`, which silently overwrites anything injected,
 *     and the real fetch then fails with a network error. That makes every
 *     button look inert for the wrong reason.
 *
 *  2. The lead id must be on `window.location.search`. lead-detail.js reads
 *     it there at the very top; passing it only to URLSearchParams leaves
 *     init() bailing with "No lead ID" and every handler doing nothing.
 *
 * Run:  node tests/test_outcome_ui.js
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
    console.log(`  PASS  ${label}`);
  } else {
    failed++;
    console.log(`  FAIL  ${label}${detail ? `  (${detail})` : ""}`);
  }
}

function read(rel) {
  return fs.readFileSync(path.join(ROOT, rel), "utf8");
}

function makeLead(overrides = {}) {
  return Object.assign(
    {
      id: 1,
      company_name: "Test Co",
      country: "NL",
      industry: "retail",
      address: "Somewhere 1",
      phone: "+31 20 000",
      website_url: null,
      has_website: false,
      performance_score: null,
      mobile_friendly: null,
      has_ssl: null,
      assessment_issues: null,
      assessed_at: null,
      has_screenshot: false,
      social_profiles: {},
      lead_score: 80,
      lead_score_tier: "High",
      score_factors: [],
      outreach_email_subject: null,
      outreach_email_body: null,
      notes: null,
      status: "New",
      status_changed_at: null,
      suppressed: false,
      deal_outcome: null,
      deal_outcome_at: null,
      deal_value: null,
      deal_currency: null,
      created_at: "2026-11-15T00:00:00",
      updated_at: "2026-11-15T00:00:00",
      deleted_at: null,
      decision_makers: [],
    },
    overrides
  );
}

const LEAD_SCRIPTS = [
  "frontend/js/shared.js",
  "frontend/js/api.js",
  "frontend/js/fixes.js",
  "frontend/js/email-link.js",
  "frontend/js/lead-links.js",
  "frontend/js/lead-detail.js",
];

const STATS_SCRIPTS = [
  "frontend/js/shared.js",
  "frontend/js/api.js",
  "frontend/js/stats.js",
];

/**
 * Evaluates the page's scripts in a sandbox with a fake DOM and a stubbed
 * fetch. Returns the elements and every request the app actually made.
 */
function runPage(htmlRel, scriptRels, options = {}) {
  const html = read(htmlRel);
  const dom = createFakeDom(html);
  const lead = options.lead || makeLead();
  const stats = options.stats;
  const routes = options.routes || [];
  const fetchCalls = [];

  async function fakeFetch(url, opts = {}) {
    const method = (opts.method || "GET").toUpperCase();
    const body = opts.body ? JSON.parse(opts.body) : null;
    fetchCalls.push({ url, method, body });

    for (const route of routes) {
      if (method === route.method && url.startsWith(route.prefix)) {
        const json = route.handler(body, url, lead);
        return jsonResponse(200, json);
      }
    }

    if (method === "GET" && /^\/api\/stats/.test(url) && stats) {
      return jsonResponse(200, stats);
    }
    if (method === "GET" && /\/activity$/.test(url)) {
      return jsonResponse(200, []);
    }
    if (method === "GET" && /^\/api\/leads\/\d+$/.test(url)) {
      return jsonResponse(200, { ...lead });
    }
    if (method === "PATCH" && /^\/api\/leads\/\d+$/.test(url)) {
      Object.assign(lead, body);
      if (body && body.deal_outcome) lead.deal_outcome_at = "2026-11-15T10:00:00";
      return jsonResponse(200, { ...lead });
    }
    return jsonResponse(404, { detail: `no fake route for ${method} ${url}` });
  }

  function jsonResponse(status, json) {
    return {
      ok: status >= 200 && status < 300,
      status,
      statusText: status === 200 ? "OK" : "Error",
      headers: { get: () => "application/json" },
      json: async () => json,
    };
  }

  const context = vm.createContext({
    document: dom.document,
    window: { location: { search: options.search || "?id=1", href: "" } },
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
    confirm: () => options.confirmAnswer !== false,
    navigator: { clipboard: { writeText: async () => {} } },
  });

  for (const rel of scriptRels) {
    vm.runInContext(read(rel), context, { filename: rel });
  }

  return { context, dom, html, fetchCalls, lead };
}

/** Lets the page's async init() settle. */
const settle = () => new Promise((r) => setTimeout(r, 60));

async function main() {
  // -------------------------------------------------------------------------
  console.log("=== 1. Every id the scripts ask for exists in its HTML ===");
  {
    const dom = createFakeDom(read("frontend/lead-detail.html"));
    const js = read("frontend/js/lead-detail.js");
    const requested = [...js.matchAll(/getElementById\("([^"]+)"\)/g)].map((m) => m[1]);
    const missing = requested.filter((id) => !dom.ids.has(id));
    check(missing.length === 0, `all ${requested.length} ids in lead-detail.js exist in the HTML`, missing.join(", "));

    const statsDom = createFakeDom(read("frontend/stats.html"));
    const statsJs = read("frontend/js/stats.js");
    const statsRequested = [...statsJs.matchAll(/getElementById\("([^"]+)"\)/g)].map((m) => m[1]);
    const statsMissing = statsRequested.filter((id) => !statsDom.ids.has(id));
    check(
      statsMissing.length === 0,
      `all ${statsRequested.length} ids in stats.js exist in the HTML`,
      statsMissing.join(", ")
    );
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 2. The outcome <select> options match the backend enum ===");
  {
    const opts = parseOptions(read("frontend/lead-detail.html"), "outcomeSelect");
    const values = opts.map((o) => o.value);
    check(values.includes(""), "there is a blank 'Not recorded' option");
    check(values.includes("Won"), "option Won exists");
    check(values.includes("Lost"), "option Lost exists");
    check(values.includes("No Reply"), "option No Reply exists");
    check(values.length === 4, `exactly 4 options (got ${values.length}: ${JSON.stringify(values)})`);

    const models = read("backend/db/models.py");
    for (const v of ["Won", "Lost", "No Reply"]) {
      check(models.includes(`= "${v}"`), `backend enum contains "${v}"`);
    }
    check(models.includes("class DealOutcome"), "DealOutcome enum class exists");
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 3. lead-detail.js loads and renders a lead ===");
  let page;
  {
    page = runPage("frontend/lead-detail.html", LEAD_SCRIPTS, { lead: makeLead() });
    await settle();

    // The error panel starts visible in the HTML and is only hidden on the
    // success path (loadLead removes "hidden" from it on failure). So the
    // honest check is: no error text was written and the content is showing.
    // An empty errorBody means loadLead never took the catch branch.
    check(
      page.dom.elements.get("detailErrorBody").textContent === "",
      "no error message was written",
      `errorBody said: ${page.dom.elements.get("detailErrorBody").textContent}`
    );
    check(
      !page.dom.elements.get("detailContent").classList.contains("hidden"),
      "the lead content is shown"
    );
    check(
      page.dom.elements.get("detailLoading").classList.contains("hidden"),
      "the loading panel is hidden after load"
    );
    check(page.dom.elements.get("companyName").textContent === "Test Co", "the company name rendered");
    check(page.fetchCalls.some((c) => c.method === "GET" && /\/api\/leads\/1$/.test(c.url)),
      "a real GET went through the app's own Api layer");
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 4. Clicking Save Outcome sends the right request ===");
  {
    const btn = page.dom.elements.get("saveOutcomeBtn");
    check(btn.listenerCount === 1, "Save Outcome has exactly one click listener");

    page.dom.elements.get("outcomeSelect").value = "Won";
    page.dom.elements.get("dealValueInput").value = "2450.50";
    page.dom.elements.get("dealCurrencyInput").value = "eur";

    const before = page.fetchCalls.length;
    await btn.fire("click");
    await settle();

    const patches = page.fetchCalls.slice(before).filter((c) => c.method === "PATCH");
    check(patches.length === 1, `exactly one PATCH was sent (got ${patches.length})`);

    const body = patches[0] ? patches[0].body : {};
    check(body.deal_outcome === "Won", `outcome sent as "Won" (got ${JSON.stringify(body.deal_outcome)})`);
    check(body.deal_value === 2450.5, `value sent as a number, not a string (got ${JSON.stringify(body.deal_value)})`);
    check(body.deal_currency === "EUR", `lower-case "eur" upper-cased before sending (got ${JSON.stringify(body.deal_currency)})`);

    check(btn.disabled === false, "the button is re-enabled afterwards");
    check(btn.textContent === "Save Outcome", `button text restored (got ${JSON.stringify(btn.textContent)})`);

    const note = page.dom.elements.get("outcomeNote").textContent;
    check(note.length > 0, "the outcome note was filled in");
    check(note.includes("EUR"), `the note mentions the saved currency (got: ${note})`);
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 5. Bad input is refused before any request ===");
  async function expectRefused(label, values) {
    const p = runPage("frontend/lead-detail.html", LEAD_SCRIPTS, { lead: makeLead() });
    await settle();
    const btn = p.dom.elements.get("saveOutcomeBtn");
    p.dom.elements.get("outcomeSelect").value = values.outcome || "";
    p.dom.elements.get("dealValueInput").value = values.value;
    p.dom.elements.get("dealCurrencyInput").value = values.currency;
    const before = p.fetchCalls.length;
    await btn.fire("click");
    await settle();
    const patches = p.fetchCalls.slice(before).filter((c) => c.method === "PATCH");
    check(patches.length === 0, `${label} sends no request`);
    return p;
  }

  await expectRefused("a negative value", { value: "-5", currency: "EUR" });
  await expectRefused("a non-numeric value", { value: "abc", currency: "EUR" });
  await expectRefused("a 4-letter currency", { value: "100", currency: "EURO" });
  await expectRefused("a currency containing a digit", { value: "100", currency: "E1R" });

  {
    // Clearing everything must send explicit nulls, which the server reads
    // as "clear this", not as "leave it alone".
    const p = runPage("frontend/lead-detail.html", LEAD_SCRIPTS, {
      lead: makeLead({ deal_outcome: "Won", deal_value: 100, deal_currency: "EUR" }),
    });
    await settle();
    const btn = p.dom.elements.get("saveOutcomeBtn");
    p.dom.elements.get("outcomeSelect").value = "";
    p.dom.elements.get("dealValueInput").value = "";
    p.dom.elements.get("dealCurrencyInput").value = "";
    const before = p.fetchCalls.length;
    await btn.fire("click");
    await settle();
    const patches = p.fetchCalls.slice(before).filter((c) => c.method === "PATCH");
    check(patches.length === 1, "clearing everything sends one request");
    const body = patches[0] ? patches[0].body : {};
    check(body.deal_outcome === null, "a blank select is sent as null (a real 'clear')");
    check(body.deal_value === null, "a blank value is sent as null");
    check(body.deal_currency === null, "a blank currency is sent as null");
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 6. The note states honestly what is and isn't counted ===");
  async function noteFor(overrides) {
    const p = runPage("frontend/lead-detail.html", LEAD_SCRIPTS, { lead: makeLead(overrides) });
    await settle();
    return p.dom.elements.get("outcomeNote").textContent;
  }

  const vNoC = await noteFor({ deal_value: 1000 });
  check(vNoC.includes("no currency"), `value without currency is flagged (got: ${vNoC})`);

  const cNoV = await noteFor({ deal_currency: "EUR" });
  check(cNoV.includes("no amount"), `currency without value is flagged (got: ${cNoV})`);

  const wonNoV = await noteFor({ deal_outcome: "Won" });
  check(wonNoV.includes("no value"), `Won with no value is flagged (got: ${wonNoV})`);

  const complete = await noteFor({ deal_outcome: "Won", deal_value: 2450.5, deal_currency: "EUR" });
  check(complete.includes("2450"), `the saved figure is shown back (got: ${complete})`);

  const empty = await noteFor({});
  check(empty.includes("No outcome recorded"), `an unset lead says so plainly (got: ${empty})`);

  // -------------------------------------------------------------------------
  console.log("\n=== 7. stats.js renders real-shaped stats ===");
  {
    const stats = {
      total_leads: 200,
      suppressed_count: 3,
      outreach_drafts_count: 40,
      by_tier: { High: 10, Medium: 20, Low: 5, "Not Scored": 165 },
      by_status: { New: 150, Contacted: 40, Responded: 5, "Not Interested": 4, Passed: 1 },
      by_country: { US: 100, NL: 50, GB: 20, CA: 10, DE: 8, CH: 4, AU: 5, AE: 3 },
      by_industry: { retail: 50, "professional services": 30, Other: 120 },
      issue_no_website: 60,
      issue_no_ssl: 25,
      issue_mobile_fail: 18,
      issue_low_performance: 33,
      needs_followup_count: 7,
      by_outcome: { Won: 4, Lost: 1, "No Reply": 1, "No Outcome": 194 },
      win_rate: 80.0,
      won_value_by_currency: { EUR: 2450.5, USD: 1000, GBP: 500 },
      won_without_value: 1,
    };
    const p = runPage("frontend/stats.html", STATS_SCRIPTS, { stats });
    await settle();

    const outcomeHtml = p.dom.elements.get("outcomeRows").innerHTML;
    for (const label of ["Won", "Lost", "No Reply", "No Outcome"]) {
      check(outcomeHtml.includes(label), `${label} row rendered`);
    }
    check(outcomeHtml.includes("194"), "the No Outcome count is shown, not hidden");

    const rate = p.dom.elements.get("winRateValue").textContent;
    check(rate === "80%", `win rate rendered as 80% (got ${JSON.stringify(rate)})`);

    const valueHtml = p.dom.elements.get("wonValueRows").innerHTML;
    for (const code of ["EUR", "USD", "GBP"]) {
      check(valueHtml.includes(code), `${code} total rendered separately`);
    }
    check(!valueHtml.includes("3,950") && !valueHtml.includes("3950"),
      "the three currencies are NOT added into one combined total");

    const gap = p.dom.elements.get("wonValueGapNote").textContent;
    check(gap.includes("1 won deal"), `the missing-value gap is stated (got: ${gap})`);
    check(gap.includes("incomplete"), "the total is labelled incomplete");
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 8. stats.js edge cases ===");
  {
    const nullStats = {
      total_leads: 10, suppressed_count: 0, outreach_drafts_count: 0,
      by_tier: { High: 0, Medium: 0, Low: 0, "Not Scored": 10 },
      by_status: { New: 10, Contacted: 0, Responded: 0, "Not Interested": 0, Passed: 0 },
      by_country: {}, by_industry: {},
      issue_no_website: 0, issue_no_ssl: 0, issue_mobile_fail: 0, issue_low_performance: 0,
      needs_followup_count: 0,
      by_outcome: { Won: 0, Lost: 0, "No Reply": 0, "No Outcome": 10 },
      win_rate: null,
      won_value_by_currency: {},
      won_without_value: 0,
    };
    const p = runPage("frontend/stats.html", STATS_SCRIPTS, { stats: nullStats });
    await settle();
    const rate = p.dom.elements.get("winRateValue").textContent;
    check(rate !== "0%", `a null win rate is not shown as 0% (got ${JSON.stringify(rate)})`);
    check(rate.length > 0, "a null win rate still shows something");
    check(p.dom.elements.get("wonValueRows").innerHTML.includes("nothing to total"),
      "no won values says so in words");

    const oddStats = Object.assign({}, nullStats, {
      by_outcome: { Won: 1, Lost: 0, "No Reply": 0, "No Outcome": 0 },
      win_rate: 100,
      won_value_by_currency: { XYZ: 500 },
    });
    const p2 = runPage("frontend/stats.html", STATS_SCRIPTS, { stats: oddStats });
    await settle();
    const oddHtml = p2.dom.elements.get("wonValueRows").innerHTML;
    check(oddHtml.includes("XYZ"), `an unknown currency code is shown as the code (got: ${oddHtml})`);
  }

  // -------------------------------------------------------------------------
  console.log("\n" + "=".repeat(62));
  console.log(`RESULT: ${passed} passed, ${failed} failed`);
  console.log("=".repeat(62));
  process.exit(failed ? 1 : 0);
}

main().catch((err) => {
  console.error("\nTest harness crashed:", err);
  process.exit(1);
});
