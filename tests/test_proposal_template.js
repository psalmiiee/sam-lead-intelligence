const assert = require("assert");
const T = require("../frontend/js/proposal-template.js");
let n = 0; const ok = (l, c) => { assert(c, "FAILED: " + l); n++; console.log("PASS  " + l); };
const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const text = (html) => html.replace(/<[^>]+>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&amp;/g, "&");

console.log("--- who may receive a proposal ---");
ok("confirmed no website -> allowed", T.proposalEligibility({ has_website: false }).ok === true);
ok("website status unknown (null/undefined) -> refused, told how to confirm", [{ has_website: null }, {}].every((l) => { const r = T.proposalEligibility(l); return !r.ok && /confirmed first/.test(r.reason) && /Confirm: no website/.test(r.reason); }));
ok("business HAS a website with a measured defect -> allowed, as a REBUILD", T.proposalEligibility({ has_website: true, performance_score: 22 }).ok === true && T.proposalEligibility({ has_website: true, performance_score: 22 }).variant === "rebuild");
ok("business HAS a website with NOTHING measured -> refused (nothing to quote)", !T.proposalEligibility({ has_website: true }).ok && /No measured problem/.test(T.proposalEligibility({ has_website: true }).title));
ok("a healthy scored site -> refused", !T.proposalEligibility({ has_website: true, performance_score: 88 }).ok);
ok("confirmed no website -> the FIRST-SITE document", T.proposalEligibility({ has_website: false }).variant === "new_site");
ok("suppressed lead -> refused (even if confirmed no website)", !T.proposalEligibility({ has_website: false, suppressed: true }).ok);

console.log("--- greeting the owner ---");
const dm = (name) => ({ decision_makers: [{ name }] });
ok("first name / single name", T.ownerGreetingName(dm("Jo Smith")) === "Jo" && T.ownerGreetingName(dm("Willem")) === "Willem");
ok("title -> 'Dr. Smith' (never 'Hi Dr.,')", T.ownerGreetingName(dm("Dr. Jo Smith")) === "Dr. Smith" && T.ownerGreetingName(dm("Mrs Jane Q. Public")) === "Mrs Public");
ok("a bare title can't be greeted", T.ownerGreetingName(dm("Dr.")) === null);
ok("no contact / blank / missing -> null", T.ownerGreetingName({}) === null && T.ownerGreetingName(dm("   ")) === null && T.ownerGreetingName({ decision_makers: [] }) === null);
ok("extra whitespace tolerated", T.ownerGreetingName(dm("  Jo   Smith ")) === "Jo");

console.log("--- dates ---");
const today = new Date(2026, 9, 24);
ok("long date + 14-day validity (crosses a month end)", T.formatLongDate(today, "en-US") === "October 24, 2026" && T.formatLongDate(T.addDays(today, 14), "en-US") === "November 7, 2026");
ok("addDays doesn't mutate the original; works across year end", today.getDate() === 24 && T.formatLongDate(T.addDays(new Date(2026, 11, 25), 14), "en-US") === "January 8, 2027");

console.log("--- placeholder counting ---");
ok("counts [brackets] and left-over $___ blanks", T.countPlaceholders("a [x] b [$___] c $___ d") === 3);
ok("signature lines (plain underscores) are NOT counted", T.countPlaceholders("Signature: __________________") === 0);
ok("empty / null safe", T.countPlaceholders("") === 0 && T.countPlaceholders(null) === 0);
ok("isPlaceholderText: whole-span match only", T.isPlaceholderText("[Your Name]") && T.isPlaceholderText(" [$___] ") && !T.isPlaceholderText("Samuel") && !T.isPlaceholderText("[Your Name] Samuel"));

console.log("--- the document ---");
const lead = { company_name: "Acme Dental", city: "Leeds", decision_makers: [{ name: "Jo Smith" }] };
const cfg = { sender_name: "Samuel Ajayi", contact_email: "sam@example.com" };
const build = (l, c) => T.buildProposalHtml(T.buildProposalData(l, c, today, "en-US"), esc);
const html = build(lead, cfg), t = text(html);
ok("addressed to the owner by name, from the sender, naming the lead's business and city", t.includes("Prepared for Jo Smith by Samuel Ajayi") && t.includes("Hi Jo, thank you") && t.includes("looked for Acme Dental online in Leeds"));
ok("date and validity filled in", t.includes("October 24, 2026") && t.includes("valid until November 7, 2026"));
ok("sender's own details are real text, not placeholders", !t.includes("[Your Name]") && !t.includes("[your email]") && !t.includes("[City]") && t.includes("sam@example.com"));
const base = T.countPlaceholders(t);
ok("full data -> exactly 15 things left for the user (prices, phone, services, about-me...)", base === 15);
const noSender = text(build(lead, {}));
ok("missing sender name -> [Your Name] appears twice (byline + provider line); missing email -> once", T.countPlaceholders(noSender) === base + 3 && (noSender.match(/\[Your Name\]/g) || []).length === 2 && (noSender.match(/\[your email\]/g) || []).length === 1);
const noCity = text(build({ ...lead, city: null }, cfg));
ok("missing city -> [City] appears twice (the city is used in two places), never the word 'null'", T.countPlaceholders(noCity) === base + 2 && (noCity.match(/\[City\]/g) || []).length === 2 && !noCity.includes("null") && !noCity.includes("undefined"));
const anon = text(build({ company_name: "Acme Dental", city: "Leeds" }, cfg));
ok("no known owner -> 'Hi there' and 'the team at Acme Dental' (no empty name)", anon.includes("Hi there, thank you") && anon.includes("Prepared for the team at Acme Dental"));
ok("signature block present and not counted", (t.match(/Signature: _+/g) || []).length === 2);

const spans = [...html.matchAll(/<span class="ph">([\s\S]*?)<\/span>/g)].map((m) => text(m[1]));
ok(`every highlighted span is genuinely a placeholder (${spans.length} spans)`, spans.length === base && spans.every(T.isPlaceholderText));
const without = text(html.replace(/<span class="ph">[\s\S]*?<\/span>/g, ""));
ok("no bracketed text exists OUTSIDE a highlighted span", !without.includes("[") && !/\$_{2,}/.test(without));

const evil = T.buildProposalHtml(T.buildProposalData({ company_name: "<img src=x onerror=alert(1)>", city: "<script>x</script>", decision_makers: [{ name: "<b>Jo</b> Smith" }] }, { sender_name: "<i>Sam</i>" }, today, "en-US"), esc);
ok("hostile business/city/owner/sender text is escaped everywhere it appears", !evil.includes("<img src=x") && !evil.includes("<script>") && !evil.includes("<b>Jo") && !evil.includes("<i>Sam"));
ok("all ten sections are there", ["What I found", "Why it matters", "What I will build", "What I need from you", "Timeline", "Investment", "You own your website", "Next steps", "About me", "Acceptance"].every((h) => html.includes(`<h2>${h}</h2>`)));
ok("makes no invented claims (no testimonials, statistics, experience or guarantees)", !/years of experience|trusted by|clients served|guarantee|\d+\s*(%|percent)\s+of\b/i.test(t));
console.log("--- what a rebuild may claim ---");
const R = (over) =>
  Object.assign(
    {
      company_name: "Acme Dental",
      city: "Leeds",
      has_website: true,
      has_ssl: true,
      website_url: "https://acme.example/",
      performance_score: 88,
      assessment_findings: [],
    },
    over
  );
ok("nothing measured -> no reasons at all (a healthy site is never accused)", T.rebuildReasons(R({})).length === 0);
ok("perf below 50 -> one speed reason, quoting Google's real number", (() => {
  const r = T.rebuildReasons(R({ performance_score: 18 }));
  return r.length === 1 && r[0].key === "slow" && r[0].headline.includes("18");
})());
ok("two speed findings are one complaint (the number wins), not two bullets", T.rebuildReasons(R({ performance_score: 18, assessment_findings: [{ id: "slow_lcp" }] })).length === 1);
ok("no certificate -> quoted as Not secure", T.rebuildReasons(R({ has_ssl: false }))[0].key === "no_certificate" && /Not secure/.test(T.rebuildReasons(R({ has_ssl: false }))[0].headline));
ok("mixed content alone (certificate fine) -> still quoted", T.rebuildReasons(R({ assessment_findings: [{ id: "not_https" }] }))[0].key === "mixed_content");
ok("unknown SSL is NOT a reason", T.rebuildReasons(R({ has_ssl: null })).length === 0);
ok("a partly-unchecked lead is not accused of anything", T.rebuildReasons(R({ assessment_tool_notes: ["Lighthouse could not run"] })).length === 0);

const rl = R({ performance_score: 18, assessment_findings: [{ id: "not_https" }] });
const rhtml = build(rl, cfg);
const rt = text(rhtml);
ok("rebuild document names the site it is about", rt.includes("https://acme.example/") && rt.includes("already has a website"));
ok("it never says the business has no website", !/couldn.t find a website|no website of your own/.test(rt));
ok("it quotes exactly the measured defects", /Not secure/.test(rt) && /18 out of 100/.test(rt));
ok("worst first: the security problem is stated before the speed number", rt.indexOf("unencrypted") < rt.indexOf("18 out of 100"));
ok("it quotes nothing that was not measured", !/accessib|search ranking|layout shift|JavaScript error|SEO/i.test(rt));
const rspans = [...rhtml.matchAll(/<span class="ph">([\s\S]*?)<\/span>/g)].map((m) => text(m[1]));
ok(`every highlighted span in the rebuild is a real placeholder (${rspans.length} spans)`, rspans.length === T.countPlaceholders(rt) && rspans.every(T.isPlaceholderText));
ok("all ten sections are in the rebuild too", ["What I found", "Why it matters", "What I will build", "What I need from you", "Timeline", "Investment", "You own your website", "Next steps", "About me", "Acceptance"].every((h) => rhtml.includes(`<h2>${h}</h2>`)));
ok("it asks for domain/hosting access (a rebuild needs it)", /domain name and hosting account/.test(rt));
ok("no invented claims in the rebuild", !/years of experience|trusted by|clients served|guarantee|\d+\s*(%|percent)\s+of\b/i.test(rt));
const noUrl = text(build(R({ performance_score: 18, website_url: null }), cfg));
ok("missing website address -> [their website address], never 'null'", noUrl.includes("[their website address]") && !noUrl.includes("null"));
ok("hostile website address is escaped", !build(R({ performance_score: 18, website_url: '"><img src=x>' }), cfg).includes("<img src=x"));
const blind = build(R({}), cfg);
ok("a site with nothing measured is refused outright", !T.proposalEligibility(R({})).ok);
ok("and a rebuild built anyway invents no complaint and never denies they have a site", !text(blind).includes("find a website of your own") && !/got wrong/.test(text(blind)));

console.log(`ALL ${n} PROPOSAL CHECKS PASSED\n`);
