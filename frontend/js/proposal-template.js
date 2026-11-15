/**
 * Proposal for a business that has NO website of its own.
 *
 * Three safety rules live here, because a proposal goes in front of a real
 * business owner:
 *   1. It is only ever prepared for a lead whose "no website" status has been
 *      CONFIRMED (has_website === false). The document literally tells the
 *      owner "I couldn't find a website of your own" — that must never be said
 *      about a business that has one, or one nobody has checked yet.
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
    return {
      ok: false,
      title: "This business already has a website",
      reason:
        "This template is for businesses without one. For a business with a site, use the audit report and the Recommended Fixes on the lead page.",
    };
  }
  return { ok: true };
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
    dateText: formatLongDate(today, locale),
    validUntilText: formatLongDate(addDays(today, 14), locale),
  };
}

/** The proposal as HTML. Unfilled items are <span class="ph">[...]</span> so they can be highlighted. */
function buildProposalHtml(d, escape) {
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
  };
}
