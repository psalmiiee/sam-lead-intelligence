# Norfolk Hideaways — three specific fixes

Prepared 28 November 2026 from the live home page (norfolkhideaways.co.uk), measured with
Google PageSpeed Insights on a phone connection.

## 1. The page is 8.5 MB, and it is not the photographs

The whole home page comes to 8,500 KB over 149 requests, and on a phone the main content
took 24 seconds to appear on one test and 46 seconds on another, where Google treats
anything over 2.5 seconds as slow.

The surprising part is where the weight sits. All the photographs together are only
772 KB. Three stylesheet files are 2,164 KB on their own, and the scripts are another
2,595 KB across 57 requests. So a guest on a phone is mostly waiting for code, not for
the cottages they came to see.

That sounds like bad luck, because the images people come for were already handled well.
Simply because the browser must download and read all of that styling before it can draw
anything at all, the page shows nothing until it is done, and a guest who was ready to
book is the one most likely to give up and go back to the search results.

The fix is to find what in those three files is actually used, drop the rest, and load
the cookie banner and carousel after the page is visible instead of before. A site of
this kind normally needs 150–250 KB of styling, not 2,164 KB.

## 2. The blue on the buttons and links is too light to read

White text on the brand blue (`#6eaaca`) measures 2.54 to 1, where normal text needs 4.5
to 1 to be readable. The same blue as text on white is also 2.54 to 1, so blue body links
fail in the same way.

That covers the main search button, the price figures on the property cards, every
"details" button, the brochure button, the inspiration and event cards, and the cookie
banner links and buttons.

Simply because that colour is carrying words rather than decoration, it should be a shade
darker so the words can be read at a glance. `#4a7a91` measures 4.68 to 1 and `#47758c`
measures 5.01 to 1, both the same hue, so the brand still looks like the brand. The red
"Late availability" button is white on `#d76161` at 3.64 to 1; `#c24545` gives 4.96 to 1.

## 3. One request is failing, and three small things are missing

One resource on the page returns HTTP 422, which is a real server-side error and worth
finding by name in the browser's network log — it is not a slow load, it is something
being rejected.

Alongside it, three small fixes that cost nothing visually: the header logo link has no
name a screen reader can announce, nor do the "view map" link and the Facebook, TikTok
and Instagram icons; and the page never declares that it is written in English, so screen
readers have to guess how to pronounce it.

---

Everything above was measured from outside, on the public page. Server response times
under real booking traffic, and the origin of the 422 request, can only be confirmed from
the site's own logs and hosting.
