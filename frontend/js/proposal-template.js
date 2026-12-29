/**
 * Proposal for a business that has NO website of its own.
 *
 * Three safety rules live here, because a proposal goes in front of a real
 * business owner:
 *   1. There are two documents and they never swap places. A lead with
 *      NO website (has_website === false) gets the "first site" proposal. A
 *      lead that HAS a site gets the REBUILD proposal only when at least one
 *      defect was actually measured on that site — it quotes those defects
 *      and nothing else. A site nobody has checked gets neither, and the
 *      "no website of your own" sentence is never printed about a business
 *      that has one.
 *   2. A suppressed (do-not-contact) lead never gets one.
 *   3. Everything the tool can't know (your prices, your phone number, what
 *      you actually saw when you searched) is left as a visible [placeholder],
 *      and the page counts the ones still unfilled so "[Your Name]" can't go
 *      out by accident.
 *
 * Pure logic, no DOM access, so it can be tested in Node. Escaping is injected.
 */

// [anything in square brackets], or a left-over "$___" price blank. Signature
// lines (plain underscores, no $) are deliberately NOT counted.
const PLACEHOLDER_RE = /\[[^\]]*\]|\$_{2,}/g;
const PLACEHOLDER_TEXT_RE = /^\s*(\[[^\]]*\]|\$_{2,})\s*$/;

function countPlaceholders(text) {
  return (String(text || "").match(PLACEHOLDER_RE) || []).length;
}

function isPlaceholderText(text) {
  return PLACEHOLDER_TEXT_RE.test(String(text || ""));
}

function proposalEligibility(lead) {
  if (lead.suppressed) {
    return {
      ok: false,
      title: "This lead is suppressed",
      reason: "It's on your do-not-contact list, so no proposal can be prepared for it.",
    };
  }
  if (lead.has_website === null || lead.has_website === undefined) {
    return {
      ok: false,
      title: "Website not checked yet",
      reason:
        "This proposal tells the owner they have no website, so that has to be confirmed first. Use the search links on the lead page, then click Confirm: no website (or add their address and run the assessment).",
    };
  }
  if (lead.has_website === true) {
    // A rebuild can only be sold on a defect that was measured. No measured
    // defect means nothing to quote, so nothing goes out.
    if (rebuildReasons(lead).length === 0) {
      return {
        ok: false,
        title: "No measured problem to rebuild on",
        reason:
          "This business has a website, but no defect has been measured on it yet. Run the assessment first — the proposal only names problems that were actually found, so there is nothing to quote until then.",
      };
    }
    return { ok: true, variant: "rebuild" };
  }
  return { ok: true, variant: "new_site" };
}

/**
 * Defects measured on a site that ALREADY EXISTS, worst first — the same
 * order the pitch uses in dashboard.js, so the email and the proposal agree.
 * Every entry reads a stored value; a check that never ran adds nothing, so the
 * document can never accuse a site of a problem nobody measured.
 */
function rebuildReasons(lead) {
  const findings = Array.isArray(lead.assessment_findings) ? lead.assessment_findings : [];
  const hasFinding = (id) => findings.some((f) => f && f.id === id);
  const perf = lead.performance_score;
  const reasons = [];
  // One bullet per kind of problem: two speed findings are one complaint to the
  // owner, and the harder evidence (Google's own number) is the one kept.
  const seen = new Set();
  const add = (group, reason) => {
    if (seen.has(group)) return;
    seen.add(group);
    reasons.push(reason);
  };

  if (lead.has_ssl === false) {
    add("ssl", {
      key: "no_certificate",
      headline: "It is marked Not secure",
      detail:
        "There is no valid security certificate, so Chrome and other browsers warn every visitor before they reach your pages.",
    });
  }
  if (hasFinding("not_https") || hasFinding("mixed_content")) {
    add("ssl", {
      key: "mixed_content",
      headline: "Parts of it are not encrypted",
      detail:
        "Some of the page loads over an unencrypted connection, which is enough for a browser to label the whole site Not secure.",
    });
  }
  if (hasFinding("site_offline")) {
    add("error", {
      key: "site_offline",
      headline: "The website does not load",
      detail:
        "The saved address returns an error or does not respond at all, so visitors cannot access the site.",
    });
  }
  if (hasFinding("broken_links")) {
    add("ux", {
      key: "broken_links",
      headline: "Some links are broken",
      detail:
        "Internal links on the site point to pages that no longer exist, which frustrates visitors and loses potential enquiries.",
    });
  }
  if (hasFinding("page_error")) {
    add("error", {
      key: "page_error",
      headline: "Some pages do not load",
      detail:
        "Pages on the site returned an error when I checked, so a visitor who follows those links sees nothing.",
    });
  }
  if (lead.has_viewport === false || hasFinding("no_viewport")) {
    add("mobile", {
      key: "mobile",
      headline: "It is not built for phones",
      detail:
        "The pages are not set up to fit a phone screen, so text and buttons are hard to read and tap on the phone most customers use.",
    });
  }
  if (perf !== null && perf !== undefined && perf < 50) {
    add("speed", {
      key: "slow",
      headline: `Mobile speed score ${perf} out of 100`,
      detail: "That is Google’s own test, run on a phone-sized screen and connection.",
    });
  }
  if (hasFinding("slow_lcp")) {
    add("speed", {
      key: "slow_lcp",
      headline: "The main content takes too long to appear",
      detail:
        "On a phone the page sits blank for longer than it should before the headline and text arrive, and people leave in that gap.",
    });
  }
  if (hasFinding("oversized_images") || hasFinding("non_modern_images")) {
    add("images", {
      key: "images",
      headline: "Images need optimising",
      detail:
        "Some images are larger than needed or in outdated formats, slowing down the page load time for visitors.",
    });
  }
  return reasons;
}

const TITLES = new Set(["mr", "mrs", "ms", "miss", "mx", "dr", "prof", "professor"]);

/** What to call the owner in "Hi ___,": first name, or "Dr. Smith" when the name starts with a title. */
function ownerGreetingName(lead) {
  const dm = (lead.decision_makers || [])[0];
  const name = dm && dm.name ? String(dm.name).trim() : "";
  if (!name) return null;
  const parts = name.split(/\s+/);
  const firstBare = parts[0].replace(/\.$/, "").toLowerCase();
  if (TITLES.has(firstBare)) {
    return parts.length > 1 ? `${parts[0]} ${parts[parts.length - 1]}` : null;
  }
  return parts[0];
}

function ownerFullName(lead) {
  const dm = (lead.decision_makers || [])[0];
  const name = dm && dm.name ? String(dm.name).trim() : "";
  return name || null;
}

function formatLongDate(date, locale) {
  return date.toLocaleDateString(locale, { year: "numeric", month: "long", day: "numeric" });
}

function addDays(date, days) {
  const copy = new Date(date);
  copy.setDate(copy.getDate() + days);
  return copy;
}

function buildProposalData(lead, config, today, locale) {
  const city = lead.city ? String(lead.city).trim() : "";
  return {
    business: lead.company_name,
    city: city || null,
    ownerFirst: ownerGreetingName(lead),
    ownerFull: ownerFullName(lead),
    senderName: config.sender_name ? String(config.sender_name).trim() || null : null,
    // Your own business name from Config. The proposal is sent BY you, so a
    // blank here falls back to a highlighted placeholder, never a guess.
    yourBusiness: config.business_name ? String(config.business_name).trim() || null : null,
    contactEmail: config.contact_email ? String(config.contact_email).trim() || null : null,
    // Only a CONFIRMED existing site can carry the rebuild document.
    variant: lead.has_website === true ? "rebuild" : "new_site",
    websiteUrl: lead.website_url ? String(lead.website_url).trim() || null : null,
    // Only the measured ones — this is the list the document prints.
    reasons: rebuildReasons(lead),
    dateText: formatLongDate(today, locale),
    validUntilText: formatLongDate(addDays(today, 14), locale),
  };
}

/** The proposal as HTML. Unfilled items are <span class="ph">[...]</span> so they can be highlighted. */
function buildProposalHtml(d, escape) {
  if (d.variant === "rebuild") return buildRebuildHtml(d, escape);
  const e = escape;
  const ph = (text) => `<span class="ph">${e(text)}</span>`;
  const fill = (value, placeholderText) => (value ? e(value) : ph(placeholderText));

  const business = e(d.business);
  const city = fill(d.city, "[City]");
  const sender = fill(d.senderName, "[Your Name]");
  const email = fill(d.contactEmail, "[your email]");
  const yourBusiness = fill(d.yourBusiness, "[Your Business Name]");
  const greeting = d.ownerFirst ? `Hi ${e(d.ownerFirst)},` : "Hi there,";
  const preparedFor = d.ownerFull ? e(d.ownerFull) : `the team at ${business}`;

  return `
<h1>Website Proposal for ${business}</h1>
<p class="proposal-byline">Prepared for ${preparedFor} by ${sender}, ${yourBusiness} · ${e(d.dateText)} · ${email} · ${ph("[your phone]")}</p>

<h2>What I found</h2>
<p>${greeting} thank you for getting back to me.</p>
<p>When I looked for ${business} online in ${city}, I couldn’t find a website of your own. ${ph("[Describe what you actually saw — for example: “I found a map listing and a Facebook page, but no site with your services, hours and contact details in one place.”]")}</p>
<p>This proposal explains what a simple website for ${business} would involve, what I need from you, and what it costs.</p>

<h2>Why it matters</h2>
<p>Many people look a business up online before they visit or call. If they can’t quickly see what you offer, when you’re open and how to reach you, some will choose a competitor who makes that easy. A website you own also means that information is accurate and under your control, instead of depending on listings that other people can edit.</p>

<h2>What I will build</h2>
<p>A mobile-friendly website for ${business} with 5 pages:</p>
<ul>
  <li><strong>Home:</strong> who you are, what you do, and a clear button to call or get in touch</li>
  <li><strong>Services:</strong> ${ph("[list your services]")}, with prices if you want them shown</li>
  <li><strong>About:</strong> your story, your team and the area you serve</li>
  <li><strong>Contact:</strong> phone, email, address with a map, opening hours and a contact form</li>
  <li>One extra page of your choice, such as a gallery, menu, booking link or FAQ</li>
</ul>
<p>Every site includes:</p>
<ul>
  <li>A design that works properly on phones, tablets and computers</li>
  <li>Secure HTTPS from day one, so visitors aren’t greeted by a “Not secure” warning</li>
  <li>Fast-loading images</li>
  <li>Your business set up for search: page titles and descriptions for ${city}, and your details in a format search engines can read</li>
  <li>Your Google Business Profile linked to the site (if you have one, or I can help you set one up)</li>
  <li>A domain name registered in your name, or I connect your existing domain</li>
</ul>

<h2>What I need from you</h2>
<ul>
  <li>Your logo (if you have one) and a few photos of your business, products or work</li>
  <li>A list of your services and, if you want them shown, your prices</li>
  <li>Your opening hours, address, phone number and email</li>
  <li>Any wording you’d like included, or I can draft it for you to approve</li>
  <li>Access to your Google Business Profile, if you have one</li>
</ul>

<h2>Timeline</h2>
<ul>
  <li><strong>Week 1:</strong> I collect your content and send you a first design to review</li>
  <li><strong>Week 2:</strong> We make up to 2 rounds of changes</li>
  <li><strong>Week 3:</strong> Final checks and launch</li>
</ul>
<p>The timeline depends on how quickly I receive your content and feedback.</p>

<h2>Investment</h2>
<p>Choose the option that fits.</p>
<ul>
  <li><strong>Starter — ${ph("[$___]")}:</strong> 3-page site (Home, Services, Contact), mobile-friendly, HTTPS, contact form and basic search setup</li>
  <li><strong>Standard — ${ph("[$___]")}:</strong> everything in Starter, plus 5 pages, Google Business Profile link-up, a gallery or menu page and speed-optimised images</li>
  <li><strong>Growth — ${ph("[$___]")}:</strong> everything in Standard, plus ${ph("[what your top option includes — for example online booking, extra pages, or a short guide to editing the site yourself]")}</li>
</ul>
<p>Optional monthly care plan — ${ph("[$___]")} per month: hosting, security updates, backups, monitoring your HTTPS certificate so it’s renewed on time, and up to ${ph("[number]")} small content changes a month.</p>
<p>Payment: 50% to start, the rest on launch. ${ph("[Domain and hosting for the first year are included / billed at cost — choose one.]")}</p>
<p>Not included unless agreed in writing: professional photography, writing large amounts of copy, online shops, and extra pages beyond those listed.</p>

<h2>You own your website</h2>
<p>Your domain and your content are yours. Once the final payment is made, the website is yours too, and if you ever stop the care plan I’ll hand over everything needed to host it elsewhere.</p>

<h2>Next steps</h2>
<ol>
  <li>Reply to this email with the option you’d like, or sign below.</li>
  <li>I send an invoice for the deposit.</li>
  <li>I send a short questionnaire for your content.</li>
  <li>Work begins, and you see the first design within about a week.</li>
</ol>
<p>This proposal is valid until ${e(d.validUntilText)}.</p>

<h2>About me</h2>
<p>${ph("[Two or three sentences about you and your work, with links to one or two sites you’ve built. Only say what’s true — if you’re just starting out, say so and focus on how you work: clear prices, a fixed timeline, and a site you own.]")}</p>

<h2>Acceptance</h2>
<p>I accept the ${ph("[Starter / Standard / Growth]")} option ${ph("[with / without]")} the monthly care plan.</p>
<p>Business: ${business}</p>
<p>Name: ______________________</p>
<p>Signature: __________________</p>
<p>Date: ______________________</p>
<p>Provider: ${sender}, ${yourBusiness}</p>
<p>Signature: __________________</p>
<p>Date: ______________________</p>
`.trim();
}

/**
 * The proposal for a business whose existing site was measured as failing.
 * It opens from what the site does wrong, never from "you have no website".
 */
function buildRebuildHtml(d, escape) {
  const e = escape;
  const ph = (text) => `<span class="ph">${e(text)}</span>`;
  const fill = (value, placeholderText) => (value ? e(value) : ph(placeholderText));

  const business = e(d.business);
  const city = fill(d.city, "[City]");
  const sender = fill(d.senderName, "[Your Name]");
  const email = fill(d.contactEmail, "[your email]");
  const yourBusiness = fill(d.yourBusiness, "[Your Business Name]");
  const site = d.websiteUrl ? e(d.websiteUrl) : ph("[their website address]");
  const greeting = d.ownerFirst ? `Hi ${e(d.ownerFirst)},` : "Hi there,";
  const preparedFor = d.ownerFull ? e(d.ownerFull) : `the team at ${business}`;
  const bullets = (d.reasons || [])
    .map((r) => `<li><strong>${e(r.headline)}.</strong> ${e(r.detail)}</li>`)
    .join("\n  ");

  // proposalEligibility() never lets a rebuild through without a measured
  // defect. If this ever runs anyway it must not invent one, so the list is
  // dropped rather than filled with something nobody measured.
  const findingsBlock = bullets
    ? `and these are the things it got wrong:</p>
<ul>
  ${bullets}
</ul>`
    : `and I have not recorded a specific problem on it yet.</p>`;

  return `
<h1>Website Proposal for ${business}</h1>
<p class="proposal-byline">Prepared for ${preparedFor} by ${sender}, ${yourBusiness} · ${e(d.dateText)} · ${email} · ${ph("[your phone]")}</p>

<h2>What I found</h2>
<p>${greeting} thank you for getting back to me.</p>
<p>${business} already has a website at ${site}, so this is not a proposal for a first website. I put the existing site through the same checks a customer’s phone does, ${findingsBlock}
<p>${ph("[Add what you saw yourself when you opened the site — for example: “the homepage was slow to appear, and the services page didn’t load at all.” Only say what you actually saw.]")}</p>
<p>This proposal explains what rebuilding it would involve, what I need from you, and what it costs.</p>

<h2>Why it matters</h2>
<p>Someone deciding whether to call you is usually on a phone, and they decide in seconds. A warning that a site is not secure, a page that never loads, or a site slow enough to give up on loses you the enquiry before you ever hear about it. The work below fixes the problems I found and keeps what already works: your address, your content, and the listings that already point at them.</p>

<h2>What I will build</h2>
<p>A rebuilt website for ${business}, published on the address you already have, ${site}, with 5 pages:</p>
<ul>
  <li><strong>Home:</strong> who you are, what you do, and a clear button to call or get in touch</li>
  <li><strong>Services:</strong> ${ph("[list your services]")}, with prices if you want them shown</li>
  <li><strong>About:</strong> your story, your team and the area you serve</li>
  <li><strong>Contact:</strong> phone, email, address with a map, opening hours and a contact form</li>
  <li>One extra page of your choice, such as a gallery, menu, booking link or FAQ</li>
</ul>
<p>Every page will be:</p>
<ul>
  <li>Built to work properly on phones, tablets and computers</li>
  <li>Served over secure HTTPS, so no visitor is greeted by a “Not secure” warning and no part of the page is left unencrypted</li>
  <li>Fast to load on a phone connection, with images sized for the screen</li>
  <li>Set up for search: page titles and descriptions for ${city}, and your details in a format search engines can read</li>
</ul>
<p>What happens to the current site: I build the new one first, you review it, and only then do I move your domain across. The current site stays up until you have approved the replacement.</p>

<h2>What I need from you</h2>
<ul>
  <li>Your logo (if you have one) and a few photos of your business, products or work</li>
  <li>A list of your services and, if you want them shown, your prices</li>
  <li>Your opening hours, address, phone number and email as you want them shown</li>
  <li>Access to your domain name and hosting account, or the login details of whoever manages them — I can walk you through finding these</li>
  <li>Any wording you want kept from the current site, or I can rewrite it for you to approve</li>
</ul>

<h2>Timeline</h2>
<ul>
  <li><strong>Week 1:</strong> I collect your content and send you a first design to review</li>
  <li><strong>Week 2:</strong> We make up to 2 rounds of changes</li>
  <li><strong>Week 3:</strong> Final checks, then I move your domain across</li>
</ul>
<p>The timeline depends on how quickly I receive your content and feedback.</p>

<h2>Investment</h2>
<p>Choose the option that fits.</p>
<ul>
  <li><strong>Starter — ${ph("[$___]")}:</strong> 3-page rebuild (Home, Services, Contact), mobile-friendly, HTTPS, contact form and basic search setup</li>
  <li><strong>Standard — ${ph("[$___]")}:</strong> everything in Starter, plus 5 pages, Google Business Profile link-up, a gallery or menu page and speed-optimised images</li>
  <li><strong>Growth — ${ph("[$___]")}:</strong> everything in Standard, plus ${ph("[what your top option includes — for example online booking, extra pages, or a short guide to editing the site yourself]")}</li>
</ul>
<p>Optional monthly care plan — ${ph("[$___]")} per month: hosting, security updates, backups, monitoring your HTTPS certificate so it’s renewed on time, and up to ${ph("[number]")} small content changes a month.</p>
<p>Payment: 50% to start, the rest on launch. ${ph("[Domain and hosting for the first year are included / billed at cost — choose one.]")}</p>
<p>Not included unless agreed in writing: professional photography, writing large amounts of copy, online shops, and extra pages beyond those listed.</p>

<h2>You own your website</h2>
<p>Your domain and your content are yours. Once the final payment is made, the website is yours too, and if you ever stop the care plan I’ll hand over everything needed to host it elsewhere.</p>

<h2>Next steps</h2>
<ol>
  <li>Reply to this email with the option you’d like, or sign below.</li>
  <li>I send an invoice for the deposit.</li>
  <li>I send a short questionnaire for your content.</li>
  <li>Work begins, and you see the first design within about a week.</li>
</ol>
<p>This proposal is valid until ${e(d.validUntilText)}.</p>

<h2>About me</h2>
<p>${ph("[Two or three sentences about you and your work, with links to one or two sites you’ve built. Only say what’s true — if you’re just starting out, say so and focus on how you work: clear prices, a fixed timeline, and a site you own.]")}</p>

<h2>Acceptance</h2>
<p>I accept the ${ph("[Starter / Standard / Growth]")} option ${ph("[with / without]")} the monthly care plan.</p>
<p>Business: ${business}</p>
<p>Name: ______________________</p>
<p>Signature: __________________</p>
<p>Date: ______________________</p>
<p>Provider: ${sender}, ${yourBusiness}</p>
<p>Signature: __________________</p>
<p>Date: ______________________</p>
`.trim();
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    PLACEHOLDER_RE,
    countPlaceholders,
    isPlaceholderText,
    proposalEligibility,
    ownerGreetingName,
    ownerFullName,
    formatLongDate,
    addDays,
    buildProposalData,
    buildProposalHtml,
    rebuildReasons,
    buildRebuildHtml,
  };
}
