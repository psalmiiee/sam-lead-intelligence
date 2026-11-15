/**
 * Builds a mailto: link that opens the user's email app with a draft
 * pre-filled. It only OPENS a compose window — nothing is ever sent from
 * here; the user reviews and presses Send themselves.
 *
 * Real limit worth designing around: email apps and browsers cap how long
 * a mailto: link can be (commonly around 2000 characters). A long draft
 * silently gets cut off or the link is ignored, so when the full link
 * would be too long we drop the body and tell the caller, which copies
 * the body to the clipboard instead. A truncated email going out would be
 * worse than one extra paste.
 *
 * Pure logic, no DOM access, so it can be tested in Node.
 */

const MAILTO_MAX_LENGTH = 1900;

function looksLikeEmail(value) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(value || "").trim());
}

/**
 * @returns {{url: string, bodyIncluded: boolean, recipientIncluded: boolean}}
 */
function buildMailtoUrl(to, subject, body, maxLength = MAILTO_MAX_LENGTH) {
  const recipientIncluded = looksLikeEmail(to);
  const recipient = recipientIncluded ? encodeURIComponent(String(to).trim()).replace(/%40/g, "@") : "";
  const head = `mailto:${recipient}`;

  const encodedSubject = encodeURIComponent(subject || "");
  // RFC 6068: line breaks in a mailto body are CRLF. Some email apps
  // (notably Outlook) mangle a bare LF.
  const encodedBody = encodeURIComponent(String(body || "").replace(/\r?\n/g, "\r\n"));

  const full = `${head}?subject=${encodedSubject}&body=${encodedBody}`;
  if (full.length <= maxLength) {
    return { url: full, bodyIncluded: true, recipientIncluded };
  }
  return { url: `${head}?subject=${encodedSubject}`, bodyIncluded: false, recipientIncluded };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { MAILTO_MAX_LENGTH, looksLikeEmail, buildMailtoUrl };
}
