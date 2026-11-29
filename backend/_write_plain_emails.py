# -*- coding: utf-8 -*-
"""One-off: store plain-language outreach emails for the pitchable leads.

Every claim here is taken from that lead's measured findings in the database.
Deliberately NOT used: page_error (in the cases where it came from the site
blocking automated checks) and any tool note. Unknown values are never
described as failures.
"""
import sqlite3
import sys

FOOTER = (
    "\n\n---\n"
    "Samuel Ajayi\n"
    "General Hospital, Omu-Aran 251103, Kwara, Nigeria\n"
    "Don't want emails like this? Reply with \"stop\" and I won't contact you again.\n"
)

SIGN = "Best,\nSam"

EMAILS = {
    55: (
        "Stoner's Pizza - the ordering page takes 6 seconds to load",
        """Hi there,

I tested your online ordering page this morning: the main content takes about 5.8 seconds to appear, against the 2.5 seconds Google treats as good. Two of the scripts on the page also throw errors while it loads, which is often what makes a menu or an order button fail when someone is hungry and impatient.

I build and fix websites for various businesses and business organizations. If it's useful, I'll send you two or three specific fixes for that page - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    134: (
        "maxwileysolicitors.co.uk shows a 'Not secure' warning",
        """Hi there,

When I opened maxwileysolicitors.co.uk, the browser flagged the connection as not secure - the certificate isn't trusted, and 11 items on the page load without encryption. Visitors get a warning before they reach you, which is a hard thing for a firm asking people to trust it with their legal problems.

On a phone the site also shows the full desktop layout shrunk down, so the text is too small to read without pinching.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific fixes? Free, no obligation either way.

""" + SIGN,
    ),
    70: (
        "Redbird LA - the page moves while it loads",
        """Hi there,

I tested redbird.la: the page re-arranges itself while it loads. I measured the instability at 1.0 - the top of Google's scale, where 0.1 or less is good - which in practice means things move while you're reading them or about to tap them.

The main content also takes about 6.8 seconds to appear on a normal connection.

I build and fix websites for various businesses and business organizations. If it's useful I'll send you two or three specific fixes - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    114: (
        "Puckator - 78 seconds before the page shows its content",
        """Hi there,

I tested puckator.co.uk this morning: the main content of the page took about 78 seconds to appear. Google treats 2.5 seconds as good, so that is well past the point where a customer has given up and gone to a competitor.

Six scripts on the page also throw errors while loading, which is often the underlying cause of a delay like that.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific fixes? Free, no obligation either way.

""" + SIGN,
    ),
    182: (
        "CollegeTown Properties - Google scores the site 37 out of 100",
        """Hi there,

I ran collegetownproperties.com through Google's page speed test: it scored 37 out of 100. Anything under 50 is considered poor, and the usual cause is heavy images or scripts loading before the content a visitor came for.

If a student is comparing apartments on their phone, a page that slow is a real chance of losing the enquiry.

I build and fix websites for various businesses and business organizations. If it's useful I'll send you two or three specific fixes - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    12: (
        "Cook & Tolley - the site takes 18 seconds to load",
        """Hi there,

I tested cooktolley.com: the main content takes about 17.8 seconds to appear, against the 2.5 seconds Google treats as good, and the page shifts around while it loads so links move after you've aimed at them.

Two parts of the page also load without encryption, which can make browsers mark the site 'Not secure'. And 23 blocks of text are hard to read against their background, especially on a phone in daylight.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific fixes? Free, no obligation either way.

""" + SIGN,
    ),
    151: (
        "Fast Lane - the site doesn't fit on a phone screen",
        """Hi there,

I tested fastlaneautoshop.co.uk: on a phone it shows the shrunken desktop page rather than a mobile layout, so text is tiny and visitors have to pinch and zoom to read it. That's the first thing a customer sees if they find you on their phone.

The page is also slow - the main content takes about 15.4 seconds to appear against the 2.5 seconds Google treats as good - and 19 images have no text description.

I build and fix websites for various businesses and business organizations. If it's useful I'll send two or three specific fixes - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    27: (
        "newmanortho.com takes 12 seconds to load on a normal connection",
        """Hi there,

I tested newmanortho.com: the main content takes about 12.1 seconds to appear, against the 2.5 seconds Google treats as good, and it comes in pieces - the page shifts as it loads, so things move after you've started reading or tapping.

Six blocks of text are also hard to read against their background, and six links are named 'click here' or 'read more', which tells a visitor - and Google - nothing about where they lead.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific fixes? Free, no obligation either way.

""" + SIGN,
    ),
    129: (
        "How holt.parish.uk appears in Google results",
        """Hi there,

I had a look at holt.parish.uk. The page has no description tag, so when it appears in Google results the search engine writes its own summary from whatever text it finds - often a line that has nothing to do with what the page is for. One of the scripts on the page also throws an error while loading.

Both are small fixes, but they change what people see before they ever click through to you.

I build and fix websites for various businesses and business organizations. If it's useful I'll send two or three specific fixes - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    30: (
        "McRae Dental - 13 seconds to load, and a 'Not secure' warning",
        """Hi there,

I tested your general and family dentistry page: the main content takes about 12.9 seconds to appear, against the 2.5 seconds Google treats as good. Part of the page also loads without encryption, which can make the browser show a 'Not secure' warning to a patient who's about to enquire.

Six blocks of text are hard to read against their background, and three links are named 'click here'.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific fixes? Free, no obligation either way.

""" + SIGN,
    ),
    120: (
        "NFU Mutual - the page shifts while it loads",
        """Hi there,

I tested nfumutual.co.uk: the page moves while it loads. I measured the instability at 0.316, against the 0.1 or less Google treats as good - in practice that means content jumps under the cursor as someone is reading or clicking.

The main content also takes about 5.8 seconds to appear.

I build and fix websites for various businesses and business organizations. If it's useful I'll send you two or three specific fixes - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    171: (
        "college-optometrists.org takes 9 seconds to load",
        """Hi there,

I tested the About page on college-optometrists.org: the main content takes about 8.9 seconds to appear, against the 2.5 seconds Google treats as good.

Four links on the page also have no text a screen reader can announce, so someone using one hears nothing when they tab to them, and one block of text is hard to read against its background.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific fixes? Free, no obligation either way.

""" + SIGN,
    ),
    170: (
        "eaoo.online takes 11 seconds to show its content",
        """Hi there,

I tested eaoo.online: the main content takes about 11 seconds to appear, against the 2.5 seconds Google treats as good. For an academy site, that's members and prospective ones leaving before they find the page they came for.

Separately, 17 links on the page are named 'click here' or 'read more', which tells a visitor and Google nothing about where they go.

I build and fix websites for various businesses and business organizations. If it's useful I'll send two or three specific fixes - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    173: (
        "sovereigngroup.com takes 12 seconds to load",
        """Hi there,

I tested sovereigngroup.com: the main content takes about 12 seconds to appear, against the 2.5 seconds Google treats as good.

Six links on the page have no text a screen reader can announce, three blocks of text are hard to read against their background, and six links are named 'click here' or 'read more'.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific fixes? Free, no obligation either way.

""" + SIGN,
    ),
    84: (
        "Atlanta Luxury Window Tinting - 56 broken scripts on the page",
        """Hi there,

I tested atlantaluxurywindowtinting.com: 56 scripts on the page throw errors while it loads. That's a lot, and it's usually what makes buttons, menus and quote forms stop working for some visitors and not others.

The main content also takes about 5.9 seconds to appear, against the 2.5 seconds Google treats as good.

I build and fix websites for various businesses and business organizations. If it's useful I'll send you two or three specific fixes - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    145: (
        "Crayford and Abbs - 18 seconds before the page appears",
        """Hi there,

I tested crayfordandabbsltd.co.uk: the main content takes about 18 seconds to appear, against the 2.5 seconds Google treats as good, and the page shifts while it loads - measured at 0.38 against the 0.1 Google treats as good - so links move after someone has aimed at them.

Nine links also have no text a screen reader can announce.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific fixes? Free, no obligation either way.

""" + SIGN,
    ),
    172: (
        "How nashcocapital.com appears in Google results",
        """Hi there,

I had a look at the contact page on nashcocapital.com. It has no description tag, so Google writes its own summary for your listing from whatever text it finds on the page - and one of the scripts on the page throws an error while loading.

For a capital firm, what shows up on that search result is often the first impression.

I build and fix websites for various businesses and business organizations. If it's useful I'll send two or three specific fixes - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    94: (
        "Rocco's European Garage - 17 seconds to load",
        """Hi there,

I tested roccoseuropeangarage.com: the main content takes about 16.6 seconds to appear, against the 2.5 seconds Google treats as good. Someone looking for a garage on their phone will usually have given up long before that.

Four blocks of text are also hard to read against their background, especially outdoors in daylight.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific fixes? Free, no obligation either way.

""" + SIGN,
    ),
    5: (
        "lawofficeofdavidcrowe.com doesn't fit on a phone screen",
        """Hi there,

I tested lawofficeofdavidcrowe.com: on a phone it shows the desktop layout shrunk down rather than a mobile version, so the text is tiny and a client has to pinch and zoom to read anything. A good share of people looking for a lawyer will be doing it on a phone.

Two scripts on the page also throw errors while loading, and the page doesn't declare its language, which screen readers rely on.

I build and fix websites for various businesses and business organizations. If it's useful I'll send two or three specific fixes - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    130: (
        "How bigskiesestates.co.uk appears in Google results",
        """Hi there,

I tested bigskiesestates.co.uk. The page has no description tag, so Google writes its own summary for your listing, and the page doesn't declare its language, which is what screen readers use to read it aloud. One of its scripts also throws an error while loading.

Individually small things, but they're what people see before they click through.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific fixes? Free, no obligation either way.

""" + SIGN,
    ),
    176: (
        "Concordia Foundation - the site doesn't fit on a phone screen",
        """Hi there,

I tested concordiafoundation.com: on a phone it shows the shrunken desktop page rather than a mobile layout, so text is tiny and needs pinching to read. That's what most visitors see first.

The main content also takes about 13.9 seconds to appear, and there's no description tag, so Google invents the summary for your search listing.

I build and fix websites for various businesses and business organizations. If it's useful I'll send two or three specific fixes - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    38: (
        "How athensorthopedicclinic.com appears in Google results",
        """Hi there,

I tested athensorthopedicclinic.com. The page has no description tag, so Google writes its own summary for your listing from whatever text it finds, and the page doesn't declare its language, which screen readers need to read it correctly. One of its scripts also throws an error while loading.

The speed side is fine - this one is about the small things that shape what patients see before they click through.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific fixes? Free, no obligation either way.

""" + SIGN,
    ),
    108: (
        "vancave.com loads without encryption",
        """Hi there,

I tested vancave.com: the site is served over a plain http connection, and three items on the page load without encryption. Browsers mark that as 'Not secure' in the address bar, which is a hard warning to meet on a page asking people for an enquiry.

The page also doesn't declare its language, so screen readers can't tell whether to read it as English.

I build and fix websites for various businesses and business organizations. If it's useful I'll send two or three specific fixes - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    26: (
        "Your website address doesn't open - gumucioplasticsurgery.com",
        """Hi there,

I tried to look at gumucioplasticsurgery.com and it doesn't open at all: the domain name no longer resolves, so the site can't load in any browser. That's what a patient would hit if they found that address on your Google listing or a business card.

If the practice has moved to a different address, that's a five-minute fix; if not, it's costing you every enquiry that tries.

I build and fix websites for various businesses and business organizations. Want me to take a proper look and send you two or three specific options? Free, no obligation either way.

""" + SIGN,
    ),
    56: (
        "Your website address doesn't open - motherphoathensga.com",
        """Hi there,

I tried to look at motherphoathensga.com and it doesn't open at all: the domain no longer resolves, so the site can't load in any browser. Someone who finds that address online - on a listing, a menu or an old flyer - gets nothing.

If it has moved, pointing the old address at the new site is a small job; if not, it's enquiries going nowhere.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific options? Free, no obligation either way.

""" + SIGN,
    ),
    60: (
        "indigoathens.com shows a certificate warning",
        """Hi there,

When I tried to open indigoathens.com, the browser refused the secure connection: the certificate is expired, issued for a different name, or not trusted. Visitors get a warning page before they reach you, and many won't go past it.

I couldn't complete a full test of the site because of that, but a certificate is usually a quick, cheap fix.

I build and fix websites for various businesses and business organizations. If it's useful I'll send you two or three specific options - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    71: (
        "Your website address doesn't open - jist-cafe.wa-cafe.com",
        """Hi there,

I tried to look at jist-cafe.wa-cafe.com and it doesn't open: the domain doesn't resolve, so the site can't load in any browser. Anyone who finds that address - on a listing, a flyer, an old social post - hits a dead end.

If the cafe has moved sites, the old address should point at the new one so nothing is lost.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific options? Free, no obligation either way.

""" + SIGN,
    ),
    115: (
        "liskeardworkshed.co.uk - certificate warning and refused connection",
        """Hi there,

I tried to open liskeardworkshed.co.uk and the connection was refused, with the certificate not trusted: the browser warns a visitor before it will show them anything, and many stop there.

I couldn't complete a full test of the site because it wouldn't load for me, but a certificate problem is usually a quick, cheap fix - and it's the first thing anyone sees.

I build and fix websites for various businesses and business organizations. If it's useful I'll send two or three specific options - free, no obligation.

Would you like me to?

""" + SIGN,
    ),
    124: (
        "Your website address doesn't open - northnorfolkinsurance.co.uk",
        """Hi there,

I tried to look at northnorfolkinsurance.co.uk and it doesn't open at all: the domain no longer resolves, so the site can't load in any browser. For an insurance broker, that's every online enquiry going nowhere - including anyone who found the address on your Google listing.

If the firm has moved to a different site, redirecting the old address is a small job.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific options? Free, no obligation either way.

""" + SIGN,
    ),
    143: (
        "Your website address doesn't open - firstformowers.co.uk",
        """Hi there,

I tried to look at firstformowers.co.uk - the address I found for the business - and it doesn't open: the domain doesn't resolve, so nothing loads in any browser. Anyone who finds that address hits a dead end, and it may simply be out of date.

If the business has moved sites, the old address should point at the new one so that traffic isn't lost.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific options? Free, no obligation either way.

""" + SIGN,
    ),
    187: (
        "Your website address doesn't open - healthunicornmike.com",
        """Hi there,

I tried to look at healthunicornmike.com and it doesn't open at all: the domain no longer resolves, so the site can't load in any browser. Whatever that address was meant to do for the business, it isn't doing it - anyone who finds it gets nothing.

If the business has a newer site, the old address should point at it.

I build and fix websites for various businesses and business organizations. Want me to send two or three specific options? Free, no obligation either way.

""" + SIGN,
    ),
}

KEEP = {34, 137, 97, 15, 45}  # already written, plain-language versions

# Words that must never reach a prospect.
BANNED = [
    "PageSpeed", "Lighthouse", "API key", "Cumulative Layout Shift",
    "Largest Contentful Paint", "assessment_tool_notes", "cliniches",
]

con = sqlite3.connect("leads.db")
con.text_factory = str
cur = con.cursor()

missing = []
for lid, (subj, body) in EMAILS.items():
    row = cur.execute(
        "SELECT company_name FROM leads WHERE id=? AND deleted_at IS NULL", (lid,)
    ).fetchone()
    if not row:
        missing.append(lid)
        continue
    bad = [b for b in BANNED if b.lower() in (subj + body).lower()]
    if bad:
        raise SystemExit(f"lead {lid}: banned wording {bad}")
    if "example.com" in body:
        raise SystemExit(f"lead {lid}: example.com placeholder")
    cur.execute(
        "UPDATE leads SET outreach_email_subject=?, outreach_email_body=?,"
        " updated_at=CURRENT_TIMESTAMP WHERE id=?",
        (subj, body + FOOTER, lid),
    )

if missing:
    raise SystemExit(f"leads not found: {missing}")

con.commit()

# Verification: every pitchable lead must now carry a body with its footer.
pitch_ids = [r[0] for r in cur.execute(
    "SELECT id FROM leads WHERE deleted_at IS NULL ORDER BY id")]
ok, problems = 0, []
for lid in pitch_ids:
    s, b = cur.execute(
        "SELECT outreach_email_subject, outreach_email_body FROM leads WHERE id=?", (lid,)
    ).fetchone()
    if not s or not b or not b.strip().endswith("I won't contact you again."):
        problems.append(lid)
    else:
        ok += 1
print(f"updated {len(EMAILS)} this run; {ok} leads have a complete draft")
print("incomplete:", problems)
con.close()
