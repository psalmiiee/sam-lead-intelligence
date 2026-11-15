/**
 * Tests frontend/js/fixes.js — the logic that decides what you tell a
 * prospect is wrong with their site.
 *
 * Run:  node tests/test_fixes.js
 *
 * The risk being tested for is not a crash. It is a wrong claim: recommending
 * a fix for a problem nobody observed, or declaring a site fine when the
 * checks simply could not run.
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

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

const ctx = vm.createContext({ console, Array, Object, String, RegExp, Map, Boolean });
vm.runInContext(fs.readFileSync(path.join(ROOT, "frontend/js/fixes.js"), "utf8"), ctx, {
  filename: "fixes.js",
});
const getRecommendedFixes = ctx.getRecommendedFixes;

function lead(overrides = {}) {
  return Object.assign(
    {
      has_website: true,
      has_ssl: true,
      mobile_friendly: null,
      performance_score: null,
      assessment_issues: [],
      assessment_findings: [],
      assessment_tool_notes: [],
    },
    overrides
  );
}

function ids(result) {
  return result.fixes.map((f) => f.id);
}

async function main() {
  console.log("=== 1. Not checked is not the same as fine ===");
  {
    const r = getRecommendedFixes(lead({ has_website: null }));
    check(r.state === "not_checked", "an unchecked lead is 'not_checked'");
    check(r.fixes.length === 0, "an unchecked lead gets no fixes");
  }

  console.log("\n=== 2. Confirmed no website ===");
  {
    const r = getRecommendedFixes(lead({ has_website: false }));
    check(r.state === "fixes", "state is 'fixes'");
    check(ids(r).join() === "no_website", "exactly the no_website fix");
  }

  console.log("\n=== 3. Healthy site, nothing found ===");
  {
    const r = getRecommendedFixes(lead());
    check(r.state === "no_issues", "state is 'no_issues'");
    check(ids(r).length === 0, "no fixes recommended");
  }

  console.log("\n=== 4. Findings pick the right fix by id, not by wording ===");
  {
    const r = getRecommendedFixes(
      lead({
        assessment_findings: [
          { id: "no_ssl", detail: "Certificate expired.", category: "error", severity: "high" },
        ],
        has_ssl: false,
      })
    );
    check(ids(r).join() === "no_ssl", "no_ssl finding -> no_ssl fix");

    // The wording is deliberately nothing like the old strings. The fix must
    // still be chosen, because matching is on id.
    const reworded = getRecommendedFixes(
      lead({
        assessment_findings: [
          { id: "no_viewport", detail: "Totally different words here.", category: "mobile" },
        ],
      })
    );
    check(ids(reworded).join() === "mobile", "reworded finding still maps to the mobile fix");

    const a11y = getRecommendedFixes(
      lead({
        assessment_findings: [
          { id: "image-alt", detail: "7 images lack alt text.", category: "accessibility" },
          { id: "color-contrast", detail: "Low contrast text.", category: "accessibility" },
        ],
      })
    );
    check(ids(a11y).join() === "accessibility", "two accessibility findings -> one fix");
    check(a11y.fixes[0].detected.length === 2, "one fix lists both findings");
  }

  console.log("\n=== 5. Related findings collapse into one fix, correctly ordered ===");
  {
    const r = getRecommendedFixes(
      lead({
        assessment_findings: [
          { id: "slow_lcp", detail: "LCP 15.0 s.", category: "performance" },
          { id: "js_errors", detail: "3 JS errors.", category: "error" },
          { id: "no_ssl", detail: "Bad cert.", category: "error" },
          { id: "no_meta_description", detail: "No description.", category: "seo" },
        ],
      })
    );
    check(ids(r)[0] === "js_errors", `crashes come first (got ${ids(r).join()})`);
    check(ids(r).includes("no_ssl"), "SSL fix present");
    check(ids(r).includes("performance"), "performance fix present");
    check(ids(r).includes("seo"), "SEO fix present");
    check(new Set(ids(r)).size === ids(r).length, "no duplicate fixes");
  }

  console.log("\n=== 6. The honesty case: tool notes are not problems ===");
  {
    const r = getRecommendedFixes(
      lead({
        assessment_findings: [],
        assessment_tool_notes: [
          "PageSpeed Insights check failed or timed out — assessment is partial.",
          "Tap-target size could not be measured — Lighthouse no longer reports this audit.",
        ],
        has_ssl: null,
        mobile_friendly: null,
        performance_score: null,
      })
    );
    check(r.state === "no_issues", "no fixes for a site where nothing was measured");
    check(r.unmeasured.length === 2, "the two unmeasured notes are reported back");
    check(
      !r.fixes.length,
      "never recommends a fix for something that was not observed"
    );
  }

  console.log("\n=== 7. Old data (no structured findings) still works ===");
  {
    const old = getRecommendedFixes(
      lead({
        assessment_findings: [],
        has_ssl: false,
        assessment_issues: ["Site does not have a valid SSL certificate."],
      })
    );
    check(ids(old).includes("no_ssl"), "legacy SSL finding still produces the SSL fix");

    const legacyPerf = getRecommendedFixes(
      lead({
        assessment_findings: [],
        performance_score: 34,
        assessment_issues: ["Largest Contentful Paint: 8.3 s."],
      })
    );
    check(ids(legacyPerf).includes("performance"), "legacy slow finding still produces the perf fix");
  }

  console.log("\n=== 8. The false-SSL scenario that inflated real scores ===");
  {
    // A healthy national-retailer site: valid SSL, good scores, no findings.
    // Before the fix this returned a confident SSL problem.
    const r = getRecommendedFixes(
      lead({
        has_ssl: true,
        assessment_findings: [],
        performance_score: 70,
        accessibility_score: 96,
      })
    );
    check(r.state === "no_issues", "a healthy site yields no fixes and no false SSL claim");
  }

  console.log("\n=== 9. Every fix id a finding can produce exists in the library ===");
  {
    const src = fs.readFileSync(path.join(ROOT, "frontend/js/fixes.js"), "utf8");
    const possible = [
      "page_error",
      "js_errors",
      "no_ssl",
      "not_https",
      "mobile",
      "performance",
      "accessibility",
      "seo",
      "no_website",
    ];
    for (const id of possible) {
      check(new RegExp(`\\b${id}:\\s*\\{`).test(src), `FIX_LIBRARY has an entry for "${id}"`);
    }

    // Real check: every entry must be usable, not merely present. A fix with
    // an empty title or no steps would render as a broken card in the UI.
    // (Earlier this asserted "no placeholder text", which failed on the word
    // "placeholder" inside legitimate accessibility advice — the assertion was
    // wrong, not the library.)
    for (const id of possible) {
      const r = getRecommendedFixes(
        lead({
          has_website: id === "no_website" ? false : true,
          has_ssl: id === "no_ssl" ? false : true,
          assessment_findings: [
            id === "no_ssl"
              ? { id: "no_ssl", detail: "x", category: "error" }
              : id === "mobile"
              ? { id: "no_viewport", detail: "x", category: "mobile" }
              : id === "performance"
              ? { id: "slow_lcp", detail: "x", category: "performance" }
              : id === "accessibility"
              ? { id: "image-alt", detail: "x", category: "accessibility" }
              : id === "seo"
              ? { id: "no_title", detail: "x", category: "seo" }
              : { id, detail: "x", category: "error" },
          ],
          has_website_is_false_too: true,
        })
      );
      const fix = r.fixes.find((f) => f.id === id);
      check(!!fix, `fix "${id}" is actually produced by a matching finding`);
      if (fix) {
        check(typeof fix.title === "string" && fix.title.length > 3, `"${id}" has a title`);
        check(typeof fix.why === "string" && fix.why.length > 30, `"${id}" explains why it matters`);
        check(Array.isArray(fix.steps) && fix.steps.length >= 3, `"${id}" has usable steps`);
        check(Array.isArray(fix.detected) && fix.detected.length > 0, `"${id}" records what was detected`);
        check(
          !fix.steps.some((s) => /TODO|lorem ipsum/i.test(s)),
          `"${id}" steps contain no unfinished filler`
        );
      }
    }
  }

  console.log("\n" + "=".repeat(62));
  console.log(`RESULT: ${passed} passed, ${failed} failed`);
  console.log("=".repeat(62));
  process.exit(failed ? 1 : 0);
}

main().catch((e) => {
  console.error("crashed:", e);
  process.exit(1);
});
