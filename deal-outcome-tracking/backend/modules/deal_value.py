"""
Deal-value totals, grouped by currency.

The one rule this module exists to enforce: **values are never summed
across currencies.** The user sells across 8 countries and may type deals
in EUR, USD, GBP, CHF, AED or AUD. Adding 1,200 EUR to 3,000 USD and calling
the result 4,200 of anything would be a fabricated number — it would look
like revenue and would be pure invention. So every total is returned per
currency, and a mixed-currency pipeline reads as several honest totals
rather than one false one.

There is no exchange-rate lookup anywhere in this app, on purpose.
"""

from db.models import DealOutcome


def summarise_deal_values(rows) -> tuple[dict[str, float], int]:
    """
    Takes (currency, value) pairs and returns (totals_by_currency, count).

    `count` is the number of deals that actually contribute to the totals —
    i.e. rows that had BOTH a value and a currency. A deal with a value but
    no currency, or a currency but no value, cannot be added to anything,
    so it is deliberately excluded from the totals rather than guessed at.
    The caller can compare `count` against its own Won count to see how many
    deals are missing a value — that gap is real information, not an error.

    Currency codes are upper-cased and stripped; the values are floats and
    are summed exactly as typed (no rounding here — formatting belongs in
    the display layer so nothing is silently lost).
    """
    totals: dict[str, float] = {}
    contributing = 0

    for currency, value in rows:
        if value is None:
            continue
        if not currency:
            # A bare number with no currency is not attributable to any
            # total, so it stays out rather than being assumed to be in
            # whichever currency happens to be most common.
            continue
        code = str(currency).strip().upper()
        if not code:
            continue
        totals[code] = totals.get(code, 0.0) + float(value)
        contributing += 1

    return totals, contributing


def outcome_counts(raw_counts: dict) -> dict[str, int]:
    """
    Normalises a grouped count into the three known outcomes plus
    "No Outcome", so the UI always gets every key and never has to guard.
    """
    out = {outcome.value: 0 for outcome in DealOutcome}
    out["No Outcome"] = 0
    for key, count in raw_counts.items():
        if key is None:
            out["No Outcome"] += count
            continue
        label = key.value if hasattr(key, "value") else str(key)
        if label in out:
            out[label] += count
        else:
            # An unexpected stored value is surfaced, not hidden — it means
            # the database holds something the enum doesn't know about.
            out[label] = count
    return out
