const assert = require("assert");
const {
  buildGmailComposeUrl,
  buildMailtoUrl,
  looksLikeEmail,
  GMAIL_MAX_LENGTH,
} = require("../frontend/js/email-link.js");

let n = 0;
const ok = (l, c) => {
  assert(c, "FAILED: " + l);
  n++;
  console.log("PASS  " + l);
};

const subject = "maxwileysolicitors.co.uk shows a 'Not secure' warning";
const body =
  'Hi there,\n\nWhen I opened maxwileysolicitors.co.uk, the browser flagged the connection as not secure.\n\nBest,\nSam\n\n---\nSamuel Ajayi\nGeneral Hospital, Omu-Aran 251103, Kwara, Nigeria\nDon\'t want emails like this? Reply with "stop" and I won\'t contact you again.';

const a = buildGmailComposeUrl("office@maxwileysolicitors.co.uk", subject, body);
const u = new URL(a.url);

ok("opens Gmail web compose, not a mailto: link", u.hostname === "mail.google.com" && u.pathname === "/mail/");
ok("uses the documented compose parameters", u.searchParams.get("view") === "cm" && u.searchParams.get("fs") === "1");
ok("recipient survives round-trip", a.recipientIncluded === true && u.searchParams.get("to") === "office@maxwileysolicitors.co.uk");
ok("subject survives apostrophes and the site name", u.searchParams.get("su") === subject);
ok("body survives round-trip with the full footer", u.searchParams.get("body") === body);
ok("no raw newline is left un-encoded in the URL", !/[\r\n]/.test(a.url));
ok("bodyIncluded is true for a normal draft", a.bodyIncluded === true);

const b = buildGmailComposeUrl("", subject, body);
ok("no address on the lead: still opens compose, no empty to=", b.recipientIncluded === false && !b.url.includes("&to="));

const c = buildGmailComposeUrl("not-an-email", subject, body);
ok("junk address is not passed to Gmail", c.recipientIncluded === false && !c.url.includes("to=not-an-email"));

const long = "x".repeat(GMAIL_MAX_LENGTH);
const d = buildGmailComposeUrl("office@example.org", subject, long);
ok("an over-long draft drops the body rather than being truncated", d.bodyIncluded === false && !d.url.includes("body=") && d.url.length < GMAIL_MAX_LENGTH);
ok("the over-long case still keeps the recipient and subject", d.url.includes("to=office%40example.org") && d.url.includes("su="));

const e = buildGmailComposeUrl("office@example.org", "", "");
ok("empty subject/body does not produce 'undefined' or 'null'", !e.url.includes("undefined") && !e.url.includes("null") && e.bodyIncluded === true);

const special = buildGmailComposeUrl("office@example.org", "A & B = C? #1", "line1\nline2 & more");
ok("& and # in the subject can't split the URL into extra parameters", [...new URL(special.url).searchParams.keys()].sort().join(",") === "body,fs,su,tf,to,view");
ok("the subject's & and # arrive intact", new URL(special.url).searchParams.get("su") === "A & B = C? #1");
ok("line breaks reach Gmail unchanged", new URL(special.url).searchParams.get("body") === "line1\nline2 & more");

ok("mailto: builder still works the way it did", buildMailtoUrl("a@b.co", "s", "b").bodyIncluded === true);
ok("looksLikeEmail still rejects junk", looksLikeEmail("nope") === false && looksLikeEmail("a@b.co") === true);

console.log(`ALL ${n} EMAIL-LINK CHECKS PASSED\n`);
