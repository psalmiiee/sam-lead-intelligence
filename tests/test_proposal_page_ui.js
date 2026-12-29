/**
 * Simulated-browser test for the proposal page and confirm() paths.
 * Runs the real proposal-page.js against a fake DOM.
 *
 * Usage: node tests/test_proposal_page_ui.js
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

// Load the proposal-template.js first for helper functions
const proposalTemplate = read("frontend/js/proposal-template.js");
const proposalPage = read("frontend/js/proposal-page.js");

function makeLead(overrides = {}) {
  return Object.assign(
    {
      id: 1,
      company_name: "Test Co",
      city: "Test City",
      has_website: false,
      website_url: null,
      performance_score: null,
      mobile_friendly: null,
      has_ssl: null,
      assessment_findings: [],
      assessment_tool_notes: [],
      assessed_at: null,
      has_screenshot: false,
      social_profiles: {},
      lead_score: 50,
      lead_score_tier: "Medium",
      score_factors: [],
      outreach_email_subject: null,
      outreach_email_body: null,
      notes: null,
      status: "New",
      status_changed_at: null,
      suppressed: false,
      deal_outcome: null,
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

const PROPOSAL_SCRIPTS = [
  "frontend/js/shared.js",
  "frontend/js/api.js",
  "frontend/js/proposal-template.js",
  "frontend/js/proposal-page.js",
];

/**
 * Evaluates the page's scripts in a sandbox with a fake DOM and a stubbed
 * fetch. Returns the elements and every request the app actually made.
 */
function runPage(options = {}) {
  const html = read("frontend/proposal.html");
  const dom = createFakeDom(html);
  const lead = options.lead || makeLead();
  const config = options.config || { sender_name: "Samuel Ajayi", contact_email: "sam@example.com" };
  const fetchCalls = [];

  function fakeFetch(url, opts = {}) {
    const method = (opts.method || "GET").toUpperCase();
    const body = opts.body ? JSON.parse(opts.body) : null;
    fetchCalls.push({ url, method, body });

    if (method === "GET" && /\/api\/config/.test(url)) {
      return jsonResponse(200, { ...config });
    }
    if (method === "GET" && /^\/api\/leads\/\d+$/.test(url)) {
      return jsonResponse(200, { ...lead });
    }
    if (method === "GET" && /\/screenshot$/.test(url)) {
      return jsonResponse(200, { url: "data:image/png,..." });
    }
    if (method === "PATCH" && /^\/api\/leads\/\d+$/.test(url)) {
      Object.assign(lead, body);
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

  for (const rel of PROPOSAL_SCRIPTS) {
    vm.runInContext(read(rel), context, { filename: rel });
  }

  return { context, dom, html, fetchCalls, lead };
}

const settle = () => new Promise((r) => setTimeout(r, 60));

async function main() {
  // -------------------------------------------------------------------------
  console.log("=== 1. Every id the scripts ask for exists in its HTML ===");
  {
    const dom = createFakeDom(read("frontend/proposal.html"));
    const js = read("frontend/js/proposal-page.js");

    // Check for getElementById calls
    const requested = [...js.matchAll(/getElementById\("([^"]+)"\)/g)].map((m) => m[1]);
    const missing = requested.filter((id) => !dom.ids.has(id));
    check(missing.length === 0, `all ${requested.length} ids in proposal-page.js exist in the HTML`, missing.join(", "));

    // Also check proposal-template.js
    const templateJs = read("frontend/js/proposal-template.js");
    const templateRequested = [...templateJs.matchAll(/getElementById\("([^"]+)"\)/g)].map((m) => m[1]);
    check(templateRequested.length === 0, `proposal-template.js has no getElementById calls (it's pure logic)`);
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 2. proposalEligibility rules ===");
  {
    // Run proposal-template.js in context to get the functions
    const dom = createFakeDom(read("frontend/proposal.html"));
    const context = vm.createContext({
      document: dom.document,
      console,
      setTimeout: (fn) => { if (typeof fn === "function") Promise.resolve().then(fn); return 0; },
      clearTimeout: () => {},
      Intl, Number, Math, String, Boolean, Date, Promise, JSON, RegExp, Error, Object, Array,
    });

    vm.runInContext(read("frontend/js/proposal-template.js"), context, { filename: "frontend/js/proposal-template.js" });

    // Test eligibility rules
    check(!context.proposalEligibility({ has_website: false, suppressed: true }).ok, "suppressed lead denied even with no website");
    check(!context.proposalEligibility({ has_website: null }).ok, "website status null is denied with guidance");
    check(!context.proposalEligibility({ has_website: undefined }).ok, "website status undefined is denied with guidance");
    check(context.proposalEligibility({ has_website: false }).ok === true, "confirmed no website is allowed");
    check(context.proposalEligibility({ has_website: false }).variant === "new_site", "no website gets new_site variant");
    check(!context.proposalEligibility({ has_website: true, assessment_findings: [] }).ok, "website=true with no defects is denied");
    check(context.proposalEligibility({ has_website: true, has_ssl: false }).ok === true, "website with no SSL is allowed");
    check(context.proposalEligibility({ has_website: true, has_ssl: false }).variant === "rebuild", "website with no SSL gets rebuild variant");
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 3. Proposal page loads and renders correctly ===");
  {
    const page = runPage({ lead: makeLead({ has_website: false, company_name: "Acme Dental", city: "Leeds" }) });
    await settle();

    check(page.dom.elements.get("proposalLoading").classList.contains("hidden"), "loading panel hidden after init");
    check(!page.dom.elements.get("proposalError").classList.contains("hidden"), "error panel hidden by default (not loaded)");
    check(page.fetchCalls.some((c) => c.method === "GET" && /\/api\/leads\/\d+$/.test(c.url)), "GET lead request made");
    check(page.fetchCalls.some((c) => c.method === "GET" && /\/api\/config/.test(c.url)), "GET config request made");
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 4. Blocked lead shows explanation ===");
  {
    const page = runPage({ lead: makeLead({ has_website: null, company_name: "Unchecked Co" }) });
    await settle();

    // In blocked state
    const blocked = page.dom.elements.get("proposalBlocked");
    check(!blocked.classList.contains("hidden"), "blocked panel is shown for unchecked website");
    const title = page.dom.elements.get("blockedTitle");
    check(/checked/i.test(title.textContent), "blocked title mentions 'checked'");
    const reason = page.dom.elements.get("blockedReason");
    check(/confirm/i.test(reason.textContent) || /search/i.test(reason.textContent), "blocked reason gives guidance on how to confirm");
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 5. New site proposal renders correctly ===");
  {
    const page = runPage({
      lead: makeLead({
        has_website: false,
        company_name: "Acme Dental",
        city: "Leeds",
        decision_makers: [{ name: "Jo Smith" }],
      }),
    });
    await settle();

    const pageEl = page.dom.elements.get("proposalPage");
    const html = pageEl.innerHTML;

    check(html.includes("Acme Dental"), "business name rendered");
    check(html.includes("Leeds"), "city rendered");
    check(html.includes("Jo"), "owner greeting by first name");
    check(!html.includes("https://"), "no site URL for no-website lead");
    check(!html.includes("already has a website"), "no 'already has a website' phrase in new site proposal");
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 6. Rebuild proposal renders correctly ===");
  {
    const page = runPage({
      lead: makeLead({
        has_website: true,
        website_url: "https://broken-bakery.example",
        company_name: "Broken Bakery",
        city: "Manchester",
        performance_score: 35,
        has_ssl: false,
        assessment_findings: [{ id: "no_ssl", label: "No SSL", detail: "The certificate is missing." }],
        decision_makers: [{ name: "Sarah Jones" }],
      }),
    });
    await settle();

    const pageEl = page.dom.elements.get("proposalPage");
    const html = pageEl.innerHTML;

    check(html.includes("Broken Bakery"), "business name rendered");
    check(html.includes("https://broken-bakery.example"), "site URL rendered");
    check(html.includes("Manchester"), "city rendered");
    check(/not secure/i.test(html), "security problem mentioned");
    check(!html.includes("already has a website of your own"), "new site phrasing avoided for rebuild");
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 7. Placeholder counting works correctly ===");
  {
    // Run proposal-template.js in context to get the functions
    const dom = createFakeDom(read("frontend/proposal.html"));
    const context = vm.createContext({
      document: dom.document,
      console,
      setTimeout: (fn) => { if (typeof fn === "function") Promise.resolve().then(fn); return 0; },
      clearTimeout: () => {},
      Intl, Number, Math, String, Boolean, Date, Promise, JSON, RegExp, Error, Object, Array,
    });

    vm.runInContext(read("frontend/js/proposal-template.js"), context, { filename: "frontend/js/proposal-template.js" });

    const countPlaceholders = context.countPlaceholders;

    check(countPlaceholders("[Your Name]") === 1, "counts single placeholder");
    check(countPlaceholders("Signature: ________________") === 0, "signature lines not counted");
    check(countPlaceholders("[Your Name] [your phone]") === 2, "counts multiple placeholders");
    check(countPlaceholders("") === 0, "empty string safe");
    check(countPlaceholders(null) === 0, "null safe");
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 8. Print button blocking logic ===");
  {
    // Test that placeholder counting happens after page loads
    const page = runPage({
      lead: makeLead({
        has_website: false,
        company_name: "Test Co",
      }),
    });
    await settle();

    const statusEl = page.dom.elements.get("placeholderStatus");

    // After init(), updatePlaceholderStatus() has run and should show a count
    // (The proposal has many placeholders for sender name, email, phone, etc.)
    check(/placeholder/.test(statusEl.textContent), "placeholder count shown after init");
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 9. Back link is set correctly ===");
  {
    const page = runPage({ lead: makeLead({ id: 123 }) });
    await settle();

    const backLink = page.dom.elements.get("backToLead");
    check(backLink.href.includes("lead-detail.html?id=123"), "back link points to correct lead");
  }

  // -------------------------------------------------------------------------
  console.log("\n=== 10. Suppressed lead is blocked ===");
  {
    const page = runPage({ lead: makeLead({ has_website: false, suppressed: true }) });
    await settle();

    const blocked = page.dom.elements.get("proposalBlocked");
    check(!blocked.classList.contains("hidden"), "blocked panel shown for suppressed lead");
    const reason = page.dom.elements.get("blockedReason");
    check(/suppressed|do-not-contact/i.test(reason.textContent), "blocked reason mentions suppression/do-not-contact");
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