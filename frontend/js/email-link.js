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

// Gmail's web compose window can be pre-filled straight from a URL, which
// avoids the mailto: handler on this machine opening the Gmail desktop app.
// Addresses never passed to a mailto: handler, so a browser that has no
// email app set no longer swallows the click.
//
// Gmail accepts a much longer address than a mailto: link, but not an
// unlimited one — past a few thousand characters its compose window opens
// empty. Same rule as above: drop the body rather than risk a cut-off draft.
const GMAIL_MAX_LENGTH = 7000;

/**
 * @returns {{url: string, bodyIncluded: boolean, recipientIncluded: boolean}}
 */
function buildGmailComposeUrl(to, subject, body, maxLength = GMAIL_MAX_LENGTH) {
  const recipientIncluded = looksLikeEmail(to);
  const head = "https://mail.google.com/mail/?view=cm&fs=1&tf=1";
  const recipient = recipientIncluded
    ? `&to=${encodeURIComponent(String(to).trim())}`
    : "";
  const encodedSubject = encodeURIComponent(subject || "");
  // Newlines are left as-is: Gmail's compose decodes them exactly, so the
  // draft arrives with the same line breaks the user read on screen.
  const encodedBody = encodeURIComponent(String(body || ""));

  const full = `${head}${recipient}&su=${encodedSubject}&body=${encodedBody}`;
  if (full.length <= maxLength) {
    return { url: full, bodyIncluded: true, recipientIncluded };
  }
  return {
    url: `${head}${recipient}&su=${encodedSubject}`,
    bodyIncluded: false,
    recipientIncluded,
  };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    MAILTO_MAX_LENGTH,
    GMAIL_MAX_LENGTH,
    looksLikeEmail,
    buildMailtoUrl,
    buildGmailComposeUrl,
  };
}
