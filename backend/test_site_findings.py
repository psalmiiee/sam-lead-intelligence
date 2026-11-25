"""Throwaway smoke test of the new findings + scoring logic. Writes nothing."""
from modules.scoring import score_lead
from modules.site_findings import extract_category_scores, extract_findings

# Real shape captured from a live PageSpeed probe of sheringhammobility.co.uk,
# trimmed to the audits this module reads.
AUDITS = {
    "http-status-code": {"score": 1, "scoreDisplayMode": "binary"},
    "errors-in-console": {"score": 1, "scoreDisplayMode": "binary"},
    "is-on-https": {"score": 1, "scoreDisplayMode": "binary"},
    "link-name": {"score": 0, "details": {"items": [{}] * 11}},
    "image-alt": {"score": 1},
    "color-contrast": {"score": 1},
    "html-has-lang": {"score": 1},
    "document-title": {"score": 1},
    "meta-description": {"score": 1},
    "crawlable-anchors": {"score": 1},
    "link-text": {"score": 1},
    "largest-contentful-paint": {"score": 0, "numericValue": 15000.0, "displayValue": "15.0 s"},
    "cumulative-layout-shift": {"score": 1, "numericValue": 0.004},
    "total-blocking-time": {"score": 1, "numericValue": 10.0},
}

print("=== 1. Findings from a real (mostly healthy) page ===")
findings, notes = extract_findings(AUDITS, has_ssl=True, has_viewport=True)
for f in findings:
    print("  {:<18} {:<7} {}".format(f["id"], f["severity"], f["detail"][:88]))
print("\n  tool notes (not problems):")
for n in notes:
    print("   -", n[:95])

print("\n=== 2. A genuinely broken page ===")
broken = {
    "http-status-code": {"score": 0},
    "errors-in-console": {"score": 0, "details": {"items": [{}] * 3}},
    "is-on-https": {"score": 0},
    "image-alt": {"score": 0, "details": {"items": [{}] * 7}},
    "cumulative-layout-shift": {"score": 0, "numericValue": 0.41},
    "total-blocking-time": {"score": 0, "numericValue": 7300.0},
}
bf, bn = extract_findings(broken, has_ssl=False, has_viewport=False)
for f in bf:
    print("  {:<18} {:<7} {}".format(f["id"], f["severity"], f["detail"][:88]))
print("\n  order check — most severe first:", [f["severity"] for f in bf])

print("\n=== 3. Nothing measurable at all (PageSpeed failed) ===")
nf, nn = extract_findings({}, has_ssl=None, has_viewport=None)
print("  findings:", nf)
print("  notes:")
for n in nn:
    print("   -", n[:95])

print("\n=== 4. Category scores ===")
lh = {
    "categories": {
        "performance": {"score": 0.61},
        "accessibility": {"score": 0.96},
        "best-practices": {"score": 0.96},
        "seo": {"score": 1.0},
    }
}
scores = extract_category_scores(lh)
print(" ", scores)
print("  missing categories are None, not 0:", extract_category_scores({"categories": {}}))

print("\n=== 5. The score, and the asymmetry that was fixed ===")
print("  four categories      :", score_lead(True, scores))
print("  one category only    :", score_lead(True, {"performance": 61}))
print("  PageSpeed failed     :", score_lead(True, {}))
print("  no website           :", score_lead(False, None))

print("\n=== 6. Assertions ===")
failures = 0


def check(cond, label):
    global failures
    if cond:
        print("  PASS ", label)
    else:
        print("  FAIL ", label)
        failures += 1


check(any(f["id"] == "slow_lcp" for f in findings), "LCP 15.0s produces a slow_lcp finding")
lcp = next(f for f in findings if f["id"] == "slow_lcp")
check("15.0 s" in lcp["detail"], "the measured LCP value is quoted, not just a number")
check(lcp["severity"] == "high", "15s LCP is rated high severity (poor)")

link = next((f for f in findings if f["id"] == "unlabelled_links"), None)
check(link is not None, "link-name score 0 produces an accessibility finding")
check(link and link["count"] == 11, "the 11 links are counted from Google's own items")
check(link and "(11 found)" in link["detail"], "the count appears at the end of the wording")
check(
    link and not link["detail"].startswith("11"),
    "the wording does not open with a raw count",
)

check(not any(f["id"] == "no_viewport" for f in findings), "no mobile finding when viewport tag is present")
check(not any(f["id"] == "no_ssl" for f in findings), "no SSL finding when SSL is valid")

check("format" not in str(findings), "no placeholder text leaked into findings")

# The dead audits must NEVER become findings, only notes.
check(not any(f["id"] == "mobile" for f in bf), "no finding invented for the missing viewport audit")
check(
    any("could not be verified" in n or "could not be read" in n for n in nn),
    "a check that genuinely did not happen is reported as a tool note",
)
# Audits Lighthouse has retired entirely are a fact about Google's tool, not
# about this business. Recording a note for them made every assessed lead look
# "partly unchecked" forever, so the filter could never empty.
check(
    not any("no longer reports" in n for n in nn),
    "an audit Lighthouse no longer returns leaves no note behind",
)
check(
    not any("no longer reports" in n for n in notes),
    "a fully measured page carries no retired-audit note",
)

check(bf[0]["severity"] == "high", "findings are sorted most severe first")

# The honesty checks that matter most:
score_failed, tier_failed, factors_failed, cov_failed = score_lead(True, {})
check(score_failed is None, "a failed PageSpeed call yields None, not 0")
check(tier_failed is None, "a failed PageSpeed call yields no tier")
check(cov_failed == 0, "coverage is 0 when nothing was measured")
check(
    any("Not scored" in f["reason"] for f in factors_failed),
    "the reason says 'Not scored' rather than implying a pass",
)

score4, tier4, factors4, cov4 = score_lead(True, scores)
check(score4 == 12, "four healthy categories give error score 12 (100 - 88), got %r" % (score4,))
check(cov4 == 4, "coverage is 4 of 4")
check(tier4 == "Low", "score 12 is tier Low")

score1, tier1, factors1, cov1 = score_lead(True, {"performance": 61})
check(score1 == 39, "one category alone gives 100 - 61 = 39, got %r" % (score1,))
check(cov1 == 1, "coverage is 1 of 4")
check(
    any("Only 1 of 4" in f["reason"] for f in factors1),
    "low coverage is stated in the factors, not hidden in the number",
)
check(
    score1 != score4,
    "a single-category score differs from a four-category one, and coverage tells them apart",
)

# No-rand: calling twice gives identical results.
check(score_lead(True, scores)[:2] == score_lead(True, scores)[:2], "scoring is deterministic")

print()
print("RESULT:", "all passed" if failures == 0 else "%d FAILED" % failures)
raise SystemExit(1 if failures else 0)
