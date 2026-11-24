"""
Deterministic lead scoring, built on Google's own numbers.

WHAT THIS REPLACED, AND WHY
---------------------------
The previous version added four hand-picked weights (40 / 25 / 20 / 15) and
presented the total as a 0-100 figure that read like a measured percentage.
It had two defects found in real data:

  * The 20-point "mobile" weight could never fire. It depended on
    `mobile_friendly`, which came from Lighthouse's `viewport` audit — an
    audit the current PageSpeed no longer returns, so `mobile_friendly` was
    None for every lead ever scored.

  * A failed check silently *lowered* the score. 53 of 64 assessed leads had
    no PageSpeed result, so the low-performance branch was skipped and they
    received no performance penalty at all, while an identical site whose
    PageSpeed call succeeded got the full weight. The same website scored
    differently depending on whether Google's API answered that minute.

So the score is now derived from Lighthouse's four category scores — real
measurements Google produced — and a lead with no measurements is reported
as **unscored** rather than being given a low number.

WHAT THE NUMBER MEANS
---------------------
`lead_score` is a PRIORITY score: how much work this lead represents, and so
how high it belongs in the list. It has two honest cases:

  * The business HAS a website — the score is `100 - mean(available category
    scores)`. 0 means Google found nothing wrong; 100 means every category
    scored 0. Every category is weighted equally, because any other weighting
    would be a preference invented here rather than something measured.

  * The business has NO website — the score is 100, because there is a whole
    site to build. This is not an "error" reading; it is the strongest
    opportunity the tool can find, and it is labelled as such in the factors.

`score_coverage` records HOW MANY of the four categories contributed. A score
built from one category is a much weaker statement than one built from four,
and the UI shows the difference. Coverage is never folded into the number:
doing so would hide missing data inside an apparently precise percentage.

A lead whose website could not be measured at all is UNSCORED (None), never 0
and never a low number assembled from whichever single check happened to work.

There is no randomness, and every point is traceable to a named Google score.
"""

TIER_HIGH_THRESHOLD = 60
TIER_MEDIUM_THRESHOLD = 30

# A lead with no website is the strongest opportunity there is: the whole
# project is greenfield. This is a real state, not a measurement.
NO_WEBSITE_SCORE = 100

CATEGORY_LABELS = {
    "performance": "Performance",
    "accessibility": "Accessibility",
    "best-practices": "Best practices",
    "seo": "SEO",
}


def score_lead(
    has_website: bool,
    category_scores: dict | None = None,
) -> tuple[int | None, str | None, list[dict], int]:
    """
    Returns (score, tier, factors, coverage).

      score    - int 0-100, or None when nothing could be measured
      tier     - "High" / "Medium" / "Low", or None when unscored
      factors  - the exact inputs behind the number, for the UI to show
      coverage - how many of the four categories were available (0-4)

    Returning None for score/tier is the important honesty change: a lead whose
    PageSpeed call failed is UNSCORED, which the Stats page already displays in
    its "Not Scored" bucket. It is never shown as 0, and never as a low score
    built from whichever single check happened to succeed.
    """
    factors: list[dict] = []

    if has_website is False:
        factors.append(
            {
                "reason": "No website found — full build opportunity",
                "points": NO_WEBSITE_SCORE,
            }
        )
        return NO_WEBSITE_SCORE, "High", factors, 0

    scores = category_scores or {}
    available = [
        (name, value)
        for name, value in scores.items()
        if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 100
    ]

    if not available:
        # Nothing measured. Say so, rather than scoring 0 ("perfect site") or
        # making up a mid-range number.
        factors.append(
            {
                "reason": (
                    "Not scored — Google returned no category scores for this site, "
                    "so there is nothing to measure. Re-run the assessment."
                ),
                "points": None,
            }
        )
        return None, None, factors, 0

    # Equal weighting across whatever came back. Each entry is a real Google
    # score, so the average is defensible without inventing a preference.
    mean_score = sum(value for _, value in available) / len(available)
    error_score = round(100 - mean_score)
    error_score = max(0, min(100, error_score))

    for name, value in sorted(available, key=lambda pair: pair[0]):
        label = CATEGORY_LABELS.get(name, name)
        # Points shown per category are "how much error this category
        # contributes", which is what makes the total explainable.
        contribution = round((100 - value) / len(available))
        factors.append(
            {
                "reason": f"Google {label} score {value}/100",
                "points": contribution,
            }
        )

    coverage = len(available)
    if coverage < 4:
        factors.append(
            {
                "reason": (
                    f"Only {coverage} of 4 Google categories were available this run — "
                    "the score rests on less evidence than usual."
                ),
                "points": None,
            }
        )

    if error_score >= TIER_HIGH_THRESHOLD:
        tier = "High"
    elif error_score >= TIER_MEDIUM_THRESHOLD:
        tier = "Medium"
    else:
        tier = "Low"

    return error_score, tier, factors, coverage
