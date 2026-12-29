/**
 * Recommended fixes for the website problems this tool can actually detect.
 *
 * Which fixes show up for a lead is decided ONLY by confirmed findings on
 * that lead — never by a guess. A lead whose website hasn't been checked
 * yet gets no fixes at all (just a prompt to run the assessment), for the
 * same reason the rest of the app refuses to treat "unknown" as "bad".
 *
 * This guidance is general. The real platform behind a site (WordPress,
 * Wix, custom code, ...) changes the exact steps, so it's a checklist for
 * you — not a promise to the prospect.
 *
 * Pure logic, no DOM access, so it can be tested in Node.
 * `backtick` segments in step text are rendered as code.
 */

const FIX_LIBRARY = {
  no_website: {
    title: "No website",
    effort: "A full project — scope depends on how many pages the business needs",
    why:
      "Customers who search for this business online find nothing from it — no opening hours, services, prices or contact details — and a competitor with a site gets the visit instead.",
    steps: [
      "Agree the basics with the owner: what the business offers, opening hours, address, phone and email, photos, and the one thing visitors should do (call, book, visit).",
      "Register a domain for the business. Make sure it is registered in the owner's name, so they keep control of it.",
      "Build a simple, mobile-first site: Home, Services, About, and Contact with a map and opening hours.",
      "Host it somewhere that includes a free HTTPS certificate from day one.",
      "Add a clear click-to-call button and a contact form.",
      "Set a page title and description naming the business and its town, and add the business details as `LocalBusiness` structured data so search engines can read them.",
      "Claim or update the business's Google Business Profile and link it to the new site.",
    ],
  },

  no_ssl: {
    title: "No valid SSL certificate",
    effort: "Often quick — depends on the host",
    why:
      "Browsers label the site \"Not secure\" or block it with a warning page, which scares visitors away, and anything typed into a form (names, phone numbers) travels unprotected. Google also treats HTTPS as a ranking signal.",
    steps: [
      "Work out which problem it is: open the site in a browser and click the warning for details. Typical causes are no certificate installed at all, an expired certificate, a certificate issued for a different name (for example `example.com` but not `www.example.com`), or one from an issuer browsers don't trust.",
      "Find out where the site is hosted (the owner, their invoices or the domain's DNS records will tell you) and get access to the hosting control panel.",
      "Most hosts can issue a free certificate (often Let's Encrypt) under SSL/TLS or Security in the control panel. Install it and switch on auto-renewal — an expired certificate is very often a failed auto-renewal.",
      "If the host can't provide one, put the site behind a service that provides free HTTPS, such as Cloudflare, and choose a mode that encrypts the whole connection (for example Cloudflare's Full (strict)), not one that only secures the visitor's side.",
      "Redirect every `http://` address to `https://` with a permanent (301) redirect, and make sure the certificate covers both the plain and the `www` version of the domain.",
      "Fix \"mixed content\": images, scripts or stylesheets still loaded from `http://` addresses trigger warnings even with a valid certificate. Update internal links, the sitemap and canonical tags as well.",
      "Verify by loading the site over `https://` and checking for the padlock, then click Re-run Assessment in this tool.",
    ],
  },

  mobile: {
    title: "Not mobile-friendly",
    effort: "The tag itself is one line; a layout that isn't responsive needs more work",
    why:
      "Without a viewport tag, phones show a shrunken desktop page, so text is tiny and visitors have to pinch and zoom. Google also primarily uses the mobile version of a page when ranking it.",
    steps: [
      "Add this line inside the `<head>` of every page template: `<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">`",
      "On WordPress, add it in the theme's header template (use a child theme so a theme update doesn't remove it), or switch to a modern responsive theme. Hosted builders such as Wix, Squarespace and Shopify normally include it already — if it's missing, check the theme or mobile settings.",
      "The tag alone is not enough: a page built only for desktop will just show its desktop layout at full phone width. Check the layout on a real phone or in Chrome's device toolbar (press F12, then the phone icon) and fix anything fixed-width using flexible widths and CSS media queries.",
      "Make sure body text is comfortably readable (around 16px), buttons and links are big enough to tap, and nothing scrolls sideways.",
      "Click Re-run Assessment in this tool to confirm.",
    ],
  },

  performance: {
    title: "Slow page load",
    effort: "Varies widely — from a quick image-compression pass to a rebuild",
    why:
      "Visitors on phones leave slow pages before they finish loading, which costs enquiries, and page speed is part of how Google evaluates a site (Core Web Vitals). Google rates a Largest Contentful Paint of 2.5 seconds or less as good.",
    steps: [
      "Run the page through pagespeed.web.dev — its Opportunities list names the exact files and fixes for this specific site. This tool records the measured vitals and category scores, but not that full per-file breakdown.",
      "Images are the usual culprit: resize them to the size they're actually shown, compress them, serve modern formats (WebP or AVIF), and lazy-load images below the first screen.",
      "Remove or delay what isn't needed on first load — chat widgets, sliders, trackers, unused fonts and plugins — and defer non-essential JavaScript and CSS.",
      "Turn on caching and compression (gzip or Brotli), and consider a CDN.",
      "If the server itself is slow to respond, move to better hosting. Heavy page-builder themes and large plugin stacks are another common cause on WordPress.",
      "Click Re-run Assessment in this tool and compare the score.",
    ],
  },

  page_error: {
    title: "The page returns an error",
    effort: "Varies — often a hosting, redirect or URL problem rather than the design",
    why:
      "Google's test browser was given an error response instead of the page. A visitor following the same link gets the same error, so this address may be losing every enquiry it receives.",
    steps: [
      "Open the exact address saved on this lead in a browser and confirm what happens — a 404, a 500, a redirect loop, or a blank page.",
      "Check the address is right. It may have been saved with a path or query string that no longer exists.",
      "If the whole site is down, check hosting: an expired plan, lapsed domain registration or a suspended account all produce this.",
      "If only one page fails, the cause is usually a broken template, a deleted post that is still linked, or a redirect pointing at nothing.",
      "Ask the host's error log for that page — it will name the actual cause rather than the symptom.",
      "Click Re-run Assessment in this tool once it loads normally.",
    ],
  },

  js_errors: {
    title: "JavaScript errors on the page",
    effort: "Usually quick once the error is found",
    why:
      "Scripts on the page throw errors while it loads. Whatever those scripts were meant to do — opening the menu, validating a contact form, a booking widget, a map — may silently do nothing for real visitors.",
    steps: [
      "Open the page in Chrome and press F12, then the Console tab, and reload. The red errors are the ones being reported.",
      "Fix the first error in the list before the others: one failed script very often causes every error after it.",
      "A common cause is a plugin or third-party widget (chat, cookie banner, slider) that was removed or updated badly — disable it and see whether the error goes.",
      "If the errors come from an analytics or tracking tag, confirm the tag is still wanted before spending time on it.",
      "Test the page's interactive parts by hand afterwards: menu, form, gallery, map. That is what the scripts were for.",
      "Click Re-run Assessment in this tool to confirm the errors are gone.",
    ],
  },

  not_https: {
    title: "Parts of the page are not encrypted",
    effort: "Usually quick — a certificate and a few links",
    why:
      "Part of the page is loaded over an insecure connection. Browsers can mark the whole page 'Not secure' because of it, which undermines trust exactly when a visitor is deciding whether to contact the business.",
    steps: [
      "Make sure the site loads fully over `https://` with a valid certificate. If the certificate is missing or broken, fix that before anything else.",
      "Then find the insecure items: in Chrome press F12, open the Console, and look for 'Mixed Content' warnings. Each one names a file loaded over `http://`.",
      "Update those addresses to `https://`, or to a relative path if the file is on the same site.",
      "Common culprits are old image links inside post content, a hard-coded `http://` in a theme setting, or a third-party widget without HTTPS support.",
      "Clear the site cache and reload with the console open until no Mixed Content warnings remain.",
      "Click Re-run Assessment in this tool to confirm.",
    ],
  },

  accessibility: {
    title: "Accessibility problems",
    effort: "Varies — some are one-line fixes, others need layout work",
    why:
      "Google's accessibility checks found content that assistive technology cannot read properly — missing image descriptions, links with no readable text, text with too little contrast, or no declared page language. Beyond the ethical point, accessibility failures are also a legal exposure for many businesses.",
    steps: [
      "Fix the cheap ones first: add `alt` text describing each image, and make sure every link has text that says where it goes (not 'click here').",
      "Give every page a declared language in the opening tag, for example `<html lang=\"en\">`.",
      "Increase contrast where flagged — darken the text or lighten the background until the ratio passes. Any free contrast checker will confirm the number.",
      "Make sure anything clickable can also be reached and used with the keyboard alone. Press Tab through the page and watch where focus goes.",
      "Where a form field is involved, give it a real `<label>` rather than relying on placeholder text.",
      "Click Re-run Assessment in this tool to see which checks now pass.",
    ],
  },

  seo: {
    title: "Search engine basics missing",
    effort: "Usually quick and high-value",
    why:
      "Google is missing the information it uses to list the site properly — no page title, no description, or links it cannot follow. These are the cheapest fixes on this list and they affect whether the business is found at all.",
    steps: [
      "Give every page a unique `<title>` naming what it offers and where — for example 'Emergency Plumber in Norwich | Smith & Sons'.",
      "Add a `<meta name=\"description\">` to each page: one sentence, written for a person deciding whether to click.",
      "Replace vague link text ('click here', 'read more') with text that describes the destination.",
      "Make sure navigation is real links (`<a href=\"...\">`), not images or JavaScript-only handlers, so search engines can follow them.",
      "Submit the site to Google Search Console so indexing problems become visible rather than guessed at.",
      "Click Re-run Assessment in this tool to confirm.",
    ],
  },

  site_offline: {
    title: "The website does not load",
    effort: "Varies — may require hosting provider access",
    why:
      "A website that returns error pages or does not respond at all is invisible to customers. They will go to a competitor who has a working site. This is a critical business risk that needs immediate attention.",
    steps: [
      "Open the exact URL saved on this lead in a browser to confirm what happens — does it show an error page, timeout, or not resolve at all?",
      "If the domain does not resolve (DNS error): check with the owner if the domain registration has expired or if DNS was recently changed.",
      "If the server responds with an error (404, 500, etc.): the hosting is active but something is wrong with the site files or configuration.",
      "If nothing responds (connection refused or timeout): the hosting account may have expired, been suspended, or DNS is misconfigured.",
      "Contact the hosting provider to check account status and any service interruptions.",
      "If content was accidentally deleted, restore from backups. Many hosts provide 30-day automatic backups for WordPress and similar platforms.",
      "Once the site is accessible, click Re-run Assessment in this tool to verify it loads.",
    ],
  },

  mixed_content: {
    title: "Mixed content on a secure page",
    effort: "Usually quick — some file editing involved",
    why:
      "Mixed content occurs when a page loads over HTTPS but some elements are requested over insecure HTTP. Browsers will either block these elements or show a security warning, damaging the user experience and the business's reputation.",
    steps: [
      "Open the site in Chrome and press F12, then the Console tab. Look for Mixed Content warnings that list the specific URLs being loaded over HTTP.",
      "Update all URLs in your HTML, CSS, and JavaScript files from http:// to https:// or to protocol-relative //.",
      "Check your CSS files and any inline styles for background images or other assets loaded over HTTP.",
      "If you find hard-coded domain names in your templates or configuration files, update them to use relative paths or HTTPS.",
      "For WordPress: search your database for http:// URLs using a plugin like Better Search Replace before making changes.",
      "Clear any site caches and reload with the console open until no Mixed Content warnings remain.",
      "Click Re-run Assessment in this tool to confirm.",
    ],
  },

  broken_links: {
    title: "Broken internal links",
    effort: "Moderate — requires careful checking of each link",
    why:
      "Broken links send visitors to 404 Not Found pages instead of what they were trying to reach. This damages credibility, frustrates users, and causes search engines to rank the site lower because of poor user experience.",
    steps: [
      "Run your site through a link checker like Dead Link Checker (deadlinkchecker.com) or use Chrome's developer tools to identify 404 errors.",
      "For each broken link, determine if the target page was moved, deleted, or if the URL was typed incorrectly.",
      "If the page was moved: set up a 301 redirect from the old URL to the new location.",
      "If the page was deleted: either restore it or update links pointing to it with the correct destination.",
      "If the link was incorrect: fix the URL in your navigation, menus, and any internal linking.",
      "Test all links after making changes to ensure nothing else broke.",
      "Click Re-run Assessment in this tool to verify the issues are resolved.",
    ],
  },

  oversized_images: {
    title: "Images larger than displayed",
    effort: "Quick — mainly finding and resizing",
    why:
      "Serving images larger than they are actually displayed wastes bandwidth and slows down the page, especially on mobile connections. This increases load time and data usage for visitors.",
    steps: [
      "Run the site through PageSpeed Insights or GTmetrix to get specific image recommendations.",
      "For each oversized image: resize it to match its maximum display size in your responsive design.",
      "Use modern image formats like WebP or AVIF for better compression.",
      "Implement responsive images with srcset and sizes attributes so browsers choose the right size.",
      "Add lazy loading to images not visible on initial page load.",
      "Verify after changes using this tool's assessment.",
    ],
  },

  non_modern_images: {
    title: "Images use outdated format",
    effort: "Quick — format conversion",
    why:
      "Modern image formats like WebP and AVIF provide better quality at smaller file sizes compared to JPEG and PNG. This means faster page loads and better user experience, especially on mobile networks.",
    steps: [
      "Convert your existing JPEG and PNG images to WebP format, or AVIF if supported by your hosting.",
      "Use tools like Squoosh.app (Google's free online tool) or ImageOptim for batch conversion.",
      "Update your HTML to reference the new WebP versions using a picture element for fallback support.",
      "Or use a WordPress plugin like Smush or ShortPixel that handles automatic WebP generation.",
      "Test that images display correctly and run the assessment again.",
    ],
  },
};

const FIX_ORDER = [
  "page_error",
  "site_offline",
  "js_errors",
  "no_ssl",
  "mixed_content",
  "broken_links",
  "not_https",
  "mobile",
  "performance",
  "oversized_images",
  "non_modern_images",
  "accessibility",
  "seo",
];

function _issues(lead) {
  const raw = Array.isArray(lead.assessment_issues) ? lead.assessment_issues : [];
  return typeof realIssues === "function" ? realIssues(raw) : raw;
}

function _findings(lead) {
  return Array.isArray(lead.assessment_findings) ? lead.assessment_findings : [];
}

/**
 * Returns { state, fixes } where state is:
 *   "not_checked" - website status unknown: no fixes, prompt to assess first
 *   "no_issues"   - checked, and nothing fixable was confirmed
 *   "fixes"       - one or more fixes apply
 * Each fix: { id, title, effort, why, steps, detected: [strings] }
 *
 * Findings now carry a stable `id`, so the fix is chosen by that id rather
 * than by searching the English wording. The old regex approach broke the
 * moment a finding was reworded, and silently produced no fix at all.
 *
 * 'unmeasured' is returned alongside the result so the UI can show that some
 * checks did not happen — "we could not test this" is not "this is fine".
 */
function getRecommendedFixes(lead) {
  if (lead.has_website === null || lead.has_website === undefined) {
    return { state: "not_checked", fixes: [], unmeasured: [] };
  }

  const make = (id, detected) => ({ id, ...FIX_LIBRARY[id], detected });
  const unmeasured = Array.isArray(lead.assessment_tool_notes) ? lead.assessment_tool_notes : [];

  if (lead.has_website === false) {
    return {
      state: "fixes",
      fixes: [make("no_website", ["Confirmed: no website found for this business."])],
      unmeasured: [],
    };
  }

  const findings = _findings(lead);
  const issues = _issues(lead);
  const found = [];

  // Group findings by the fix they imply, so three accessibility findings
  // produce one "Accessibility" fix listing all three, not three near-identical
  // fixes the user has to read separately.
  const byFix = new Map();
  const addTo = (fixId, text) => {
    if (!byFix.has(fixId)) byFix.set(fixId, []);
    if (text) byFix.get(fixId).push(text);
  };

  if (findings.length > 0) {
    for (const f of findings) {
      const id = f && f.id;
      if (id === "no_ssl") addTo("no_ssl", f.detail);
      else if (id === "not_https" || id === "mixed_content") addTo("not_https", f.detail);
      else if (id === "no_viewport") addTo("mobile", f.detail);
      else if (id === "page_error") addTo("page_error", f.detail);
      else if (id === "site_offline") addTo("site_offline", f.detail);
      else if (id === "js_errors") addTo("js_errors", f.detail);
      else if (id === "slow_lcp" || id === "layout_shift" || id === "blocking_time")
        addTo("performance", f.detail);
      else if (id === "oversized_images") addTo("oversized_images", f.detail);
      else if (id === "non_modern_images") addTo("non_modern_images", f.detail);
      else if (id === "broken_links") addTo("broken_links", f.detail);
      else if (f.category === "accessibility") addTo("accessibility", f.detail);
      else if (f.category === "security") addTo("not_https", f.detail);
      else if (f.category === "seo") addTo("seo", f.detail);
    }
  } else {
    // Old data written before findings were structured. Fall back to the
    // previous string matching so historical leads still show something
    // truthful, rather than suddenly claiming they have no problems.
    if (lead.has_ssl === false) addTo("no_ssl", "Site does not have a valid SSL certificate.");
    // Only a note that *states a problem* counts. A line merely mentioning
    // "viewport" (including a note saying it was declared, or a tool note that
    // could not be measured) must not be turned into a mobile fix.
    const viewportNotes = issues.filter((i) =>
      /(no|not|missing|lacks?|without|absent)\b[^.]{0,40}viewport|viewport[^.]{0,40}\b(no|not|missing|absent)\b/i.test(i)
    );
    if (lead.mobile_friendly === false || viewportNotes.length > 0) {
      addTo("mobile", viewportNotes[0] || "Fails the mobile-usability check.");
    }
    const score = lead.performance_score;
    if (score !== null && score !== undefined && score < 50) {
      addTo("performance", `Mobile performance score ${score}/100.`);
      issues.filter((i) => /largest contentful paint/i.test(i)).forEach((i) => addTo("performance", i));
    }
  }

  for (const [fixId, detected] of byFix.entries()) {
    if (!FIX_LIBRARY[fixId]) continue;
    found.push(make(fixId, detected));
  }

  found.sort((a, b) => {
    const ai = FIX_ORDER.indexOf(a.id);
    const bi = FIX_ORDER.indexOf(b.id);
    return (ai === -1 ? 99 : ai) - (bi === -1 ? 99 : bi);
  });
  return { state: found.length ? "fixes" : "no_issues", fixes: found, unmeasured };
}

function _plain(text) {
  return String(text).replace(/`/g, "");
}

/** A copy-paste checklist for proposals and quotes. */
function fixesToPlainText(lead, result) {
  const header = `Recommended fixes for ${lead.company_name}${lead.website_url ? ` (${lead.website_url})` : ""}`;
  if (result.state !== "fixes") return `${header}\n\nNo confirmed website problems to fix.`;

  const blocks = result.fixes.map((fix, index) => {
    const lines = [`${index + 1}. ${fix.title}  [${fix.effort}]`];
    fix.detected.forEach((d) => lines.push(`   Detected: ${_plain(d)}`));
    lines.push(`   Why it matters: ${_plain(fix.why)}`);
    lines.push("   Steps:");
    fix.steps.forEach((s, i) => lines.push(`     ${i + 1}) ${_plain(s)}`));
    return lines.join("\n");
  });
  return `${header}\n\n${blocks.join("\n\n")}\n\nGeneral guidance — exact steps depend on the site's platform.`;
}

/** HTML for the lead-detail card. `escape` is injected so this stays DOM-free. */
function fixesToHtml(result, escape) {
  const inline = (text) => escape(text).replace(/`([^`]+)`/g, "<code>$1</code>");

  if (result.state === "not_checked") {
    return `<div class="finding">Website not checked yet — click Re-run Assessment above (or confirm it has no website) to see recommended fixes.</div>`;
  }
  if (result.state === "no_issues") {
    return `<div class="finding">No confirmed website problems to fix on this lead.</div>`;
  }

  const blocks = result.fixes
    .map(
      (fix) => `
    <details open style="border:1px solid var(--hairline); border-radius:var(--radius-sm); margin-bottom:0.5rem;">
      <summary style="cursor:pointer; padding:0.5rem 0.625rem; font-weight:600; display:flex; justify-content:space-between; gap:0.75rem; flex-wrap:wrap;">
        <span>${escape(fix.title)}</span>
        <span style="color:var(--text-muted); font-weight:400; font-size:0.75rem;">${escape(fix.effort)}</span>
      </summary>
      <div style="padding:0 0.75rem 0.75rem 0.75rem; font-size:0.8125rem; line-height:1.5;">
        ${fix.detected.map((d) => `<div style="color:var(--text-muted);">Detected: ${escape(d)}</div>`).join("")}
        <p style="margin:0.5rem 0;"><strong>Why it matters.</strong> ${inline(fix.why)}</p>
        <ol style="margin:0; padding-left:1.25rem;">
          ${fix.steps.map((s) => `<li style="margin-bottom:0.25rem;">${inline(s)}</li>`).join("")}
        </ol>
      </div>
    </details>`
    )
    .join("");

  return (
    blocks +
    `<div style="color:var(--text-muted); font-size:0.6875rem; margin-top:0.25rem;">General guidance — the site's actual platform changes the exact steps.</div>`
  );
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { FIX_LIBRARY, getRecommendedFixes, fixesToPlainText, fixesToHtml };
}
