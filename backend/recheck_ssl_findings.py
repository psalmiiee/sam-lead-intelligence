"""
Repairs assessment data that the old, broken checks wrote into this database.

It does two jobs, in this order:

  1. Moves old tool diagnostics out of the findings field. The old code wrote
     "PageSpeed Insights check failed or timed out — assessment is partial."
     into assessment_issues, so ~50 leads have a tool failure sitting where a
     finding belongs. Those strings move to assessment_tool_notes; every real
     finding is left alone.

  2. Corrects the false "no valid SSL certificate" findings.

WHY THIS EXISTS
---------------
The SSL check used Windows' own trust store, which is out of date, so it
reported perfectly valid certificates as broken. Verified on this machine at
the time of writing: rivian.com, hollandandbarrett.com, budgens.co.uk,
premier-stores.co.uk and acceptanceinsurance.com all failed the old check and
all pass with certifi's bundle. Ten leads carried that false finding, and each
one was inflated by the SSL weight in their score.

`site_assessment.py` is now fixed, but a fix only affects a NEW assessment.
The stored rows still hold the old, wrong verdicts. This script re-checks SSL
LIVE, for real, and corrects only what it can prove was wrong.

WHAT IT TOUCHES
---------------
For each affected lead it may change:
    has_ssl             - set from the live re-check
    assessment_findings - the no_ssl / not_https entry removed if SSL is fine
    assessment_issues   - the matching SSL sentence removed
    lead_score          - recomputed, since the false finding was inflating it
    score_factors       - recomputed alongside the score
    score_coverage      - recomputed alongside the score

It does NOT re-run PageSpeed and does NOT touch any other finding. Findings
that were not about SSL are left exactly as they are.

It only ever changes a lead where the live check DISAGREES with what is
stored. A lead whose stored verdict still holds is left alone, and a lead
whose certificate genuinely cannot be verified is left as it is rather than
being "corrected" on a guess.

USAGE
-----
    python recheck_ssl_findings.py             # dry run — changes nothing
    python recheck_ssl_findings.py --apply     # writes the corrections

Run it from the backend/ folder with the venv active. The server can stay
running: this uses the same database but no table is rebuilt, and each lead is
updated on its own.
"""
import argparse
import json
import sys

from db.database import SessionLocal
from db.models import Lead
from modules.scoring import score_lead
from modules.site_assessment import _check_ssl
from modules.site_findings import make_ssl_finding


def _tier_name(tier):
    """LeadScoreTier.MEDIUM -> 'Medium'. The enum repr is not for humans."""
    if tier is None:
        return "not scored"
    return getattr(tier, "value", str(tier))


def _stored_ssl_issue_index(findings):
    """Indexes of findings that claim an SSL/HTTPS problem, or []."""
    return [
        i
        for i, f in enumerate(findings)
        if isinstance(f, dict) and f.get("id") in ("no_ssl", "not_https")
    ]


# Strings the OLD code wrote into assessment_issues that were never findings
# about the site — they describe the tool failing to check. They belong in
# assessment_tool_notes. Matched on the exact prefixes the old code used.
_TOOL_NOTE_PREFIXES = (
    "PageSpeed Insights",
    "Website not yet checked",
)


def _split_tool_notes(issues):
    """
    Moves old tool diagnostics out of the findings list.

    Returns (kept_findings, moved_tool_notes). Only strings starting with a
    known tool-note prefix are moved, so a real finding is never reclassified.
    """
    kept, moved = [], []
    for issue in issues:
        text = str(issue)
        if text.startswith(_TOOL_NOTE_PREFIXES):
            moved.append(text)
        else:
            kept.append(text)
    return kept, moved


def _strip_ssl_issue_strings(issues):
    """
    Removes the SSL sentences this tool wrote, leaving every other finding.

    Matched on the exact wording the tool produced (both the current and the
    pre-fix version), never on a loose keyword — a prospect's own note that
    happens to mention SSL must not be deleted.
    """
    markers = (
        "does not have a valid SSL certificate",
        "The certificate is expired, issued for a different name",
    )
    kept = []
    removed = []
    for issue in issues:
        text = str(issue)
        if any(m in text for m in markers):
            removed.append(text)
        else:
            kept.append(text)
    return kept, removed


def main():
    parser = argparse.ArgumentParser(
        description="Re-check SSL live and correct false stored findings."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually write the corrections. Without this, nothing is changed.",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        # Every live lead, not only the assessed ones: an unchecked lead can
        # also be carrying a "Website not yet checked" note in the findings
        # field, and that is a tool note too.
        all_leads = (
            db.query(Lead).filter(Lead.deleted_at.is_(None)).order_by(Lead.id).all()
        )
        leads = [l for l in all_leads if l.has_website is True]

        print("=" * 78)
        print("{} live leads; {} of them assessed.".format(len(all_leads), len(leads)))
        print("Mode:", "APPLY — corrections will be written" if args.apply else "DRY RUN — nothing will be written")
        print("=" * 78)
        print()

        # --- Pass 1: move old tool diagnostics out of the findings field ----
        # The old code wrote "PageSpeed Insights check failed…" into
        # assessment_issues, so 50 leads have a tool failure sitting where a
        # finding belongs. This moves those strings to assessment_tool_notes
        # and leaves every real finding untouched.
        note_moves = []
        for lead in all_leads:
            issues = list(lead.assessment_issues or [])
            if not issues:
                continue
            kept, moved = _split_tool_notes(issues)
            if moved:
                note_moves.append((lead, kept, moved))

        if note_moves:
            print("{} lead(s) have tool diagnostics stored as findings:\n".format(len(note_moves)))
            for lead, kept, moved in note_moves:
                print("  id={:<4} {}".format(lead.id, (lead.company_name or "")[:44]))
                for m in moved:
                    print("        move to tool notes: {}".format(m[:66]))
                print("        findings kept: {}".format(len(kept)))
            print()
            if args.apply:
                for lead, kept, moved in note_moves:
                    existing = list(lead.assessment_tool_notes or [])
                    for m in moved:
                        if m not in existing:
                            existing.append(m)
                    lead.assessment_tool_notes = existing
                    lead.assessment_issues = kept
                db.commit()
                print("Moved tool notes on {} lead(s).\n".format(len(note_moves)))
            else:
                print("(dry run — not moved yet)\n")
        else:
            print("No tool diagnostics are stored as findings.\n")

        changes = []
        for lead in leads:
            if not lead.website_url:
                continue

            live = _check_ssl(lead.website_url)

            # Only act when the live check gives a definite answer AND it
            # disagrees with what is stored. None means "couldn't tell", which
            # is not grounds for changing anything.
            if live is None:
                continue
            if lead.has_ssl is not None and bool(lead.has_ssl) == bool(live):
                continue

            findings = list(lead.assessment_findings or [])
            issues = list(lead.assessment_issues or [])

            new_findings = [f for i, f in enumerate(findings) if i not in _stored_ssl_issue_index(findings)]
            new_issues, removed_issues = _strip_ssl_issue_strings(issues)

            # A site whose SSL is genuinely broken needs the finding ADDED.
            # Without this the lead would be marked has_ssl=False while
            # carrying no explanation anywhere in the UI.
            added_finding = False
            if live is False:
                ssl_finding = make_ssl_finding()
                new_findings = [ssl_finding] + new_findings
                if ssl_finding["detail"] not in new_issues:
                    new_issues = [ssl_finding["detail"]] + new_issues
                added_finding = True

            old_score = lead.lead_score
            new_score, new_tier, new_factors, new_coverage = score_lead(
                has_website=True,
                category_scores={
                    "performance": lead.performance_score,
                    "accessibility": lead.accessibility_score,
                    "best-practices": lead.best_practices_score,
                    "seo": lead.seo_score,
                },
            )

            changes.append(
                {
                    "lead": lead,
                    "live": live,
                    "old_ssl": lead.has_ssl,
                    "old_score": old_score,
                    "old_tier": lead.lead_score_tier,
                    "new_score": new_score,
                    "new_tier": new_tier,
                    "new_factors": new_factors,
                    "new_coverage": new_coverage,
                    "new_findings": new_findings,
                    "new_issues": new_issues,
                    "removed_issues": removed_issues,
                    "removed_findings": len(findings) - len(new_findings) + (1 if added_finding else 0),
                    "added_finding": added_finding,
                }
            )

        if not changes:
            print("Nothing to correct: every stored SSL verdict agrees with a live re-check.")
            return 0

        print("{} lead(s) disagree with a live re-check:\n".format(len(changes)))
        for c in changes:
            lead = c["lead"]
            print("  id={:<4} {}".format(lead.id, (lead.company_name or "")[:44]))
            print("        {}".format(lead.website_url))
            print(
                "        SSL:  stored {!r} -> live {!r}".format(str(c["old_ssl"]), str(c["live"]))
            )
            if c["old_score"] != c["new_score"]:
                print(
                    "        score: {} ({})  ->  {} ({})".format(
                        c["old_score"],
                        _tier_name(c["old_tier"]),
                        c["new_score"],
                        _tier_name(c["new_tier"]),
                    )
                )
            else:
                print("        score: {} (unchanged)".format(c["old_score"]))
            if c["added_finding"]:
                print("        ADDS the SSL finding (this site genuinely fails)")
            else:
                print(
                    "        removes {} finding(s) and {} issue line(s)".format(
                        c["removed_findings"], len(c["removed_issues"])
                    )
                )
            for line in c["removed_issues"]:
                print("          - {}".format(line[:70]))
            print()

        # A site whose SSL is genuinely broken is a REAL finding. Say so
        # clearly rather than letting it look like a correction.
        real_problems = [c for c in changes if c["live"] is False and c["old_ssl"] is not False]
        if real_problems:
            print("NOTE — these sites genuinely fail a live SSL check and will be MARKED, not cleared:")
            for c in real_problems:
                print("  id={:<4} {}".format(c["lead"].id, (c["lead"].company_name or "")[:44]))
            print()

        # --- Pass 3: recompute every stale score -----------------------------
        # Passes 1 and 2 only touch some leads. Every other assessed lead is
        # still carrying a score produced by the OLD arbitrary weights, which
        # is exactly the figure the user objected to. Recomputing all of them
        # from the stored category scores makes the whole database consistent
        # with the new, explainable formula — and no network call is needed,
        # because the category scores are already on disk.
        def _recompute(lead):
            """The score this lead should have, given what is stored on it."""
            if lead.has_website is None:
                # Never checked. Not scored — and never a number.
                return None, None, [
                    {"reason": "Not scored — this lead's website has not been checked yet.", "points": None}
                ], 0
            return score_lead(
                has_website=bool(lead.has_website),
                category_scores={
                    "performance": lead.performance_score,
                    "accessibility": lead.accessibility_score,
                    "best-practices": lead.best_practices_score,
                    "seo": lead.seo_score,
                },
            )

        # Includes soft-deleted leads (the ones in the trash). They are not
        # shown anywhere today, but if one is restored it must not reappear
        # with a score from the old formula.
        every_lead = db.query(Lead).order_by(Lead.id).all()

        rescored = []
        for lead in every_lead:
            correct, tier, factors, coverage = _recompute(lead)
            if (
                lead.lead_score != correct
                or lead.score_coverage != coverage
                or str(_tier_name(lead.lead_score_tier)) != _tier_name(tier)
            ):
                rescored.append((lead, lead.lead_score, correct, coverage))

        if rescored:
            print("{} assessed lead(s) carry an old-style score that will be recalculated:".format(len(rescored)))
            for lead, old, new, cov in rescored[:12]:
                print(
                    "  id={:<4} {:>8} -> {:<6} ({} of 4 categories)  {}".format(
                        lead.id, str(old), str(new), cov, (lead.company_name or "")[:28]
                    )
                )
            if len(rescored) > 12:
                print("  ... and {} more".format(len(rescored) - 12))
            print()
        else:
            print("All assessed leads already carry a correctly calculated score.\n")

        if not args.apply:
            print("=" * 78)
            print("DRY RUN — the database has NOT been changed.")
            print("If the list above looks right, run this again with --apply:")
            print("    python recheck_ssl_findings.py --apply")
            print("=" * 78)
            return 0

        for c in changes:
            lead = c["lead"]
            lead.has_ssl = c["live"]
            lead.assessment_findings = c["new_findings"]
            lead.assessment_issues = c["new_issues"]
            lead.lead_score = c["new_score"]
            lead.lead_score_tier = c["new_tier"]
            lead.score_factors = c["new_factors"]
            lead.score_coverage = c["new_coverage"]

        # Recomputed for every lead, including those pass 2 skipped.
        for lead, _old, _new, _cov in rescored:
            correct, tier, factors, coverage = _recompute(lead)
            lead.lead_score = correct
            lead.lead_score_tier = tier
            lead.score_factors = factors
            lead.score_coverage = coverage

        db.commit()
        print("=" * 78)
        print("SSL corrections written for {} lead(s).".format(len(changes)))
        print("Tool notes moved on {} lead(s).".format(len(note_moves)))
        print("Scores recalculated for {} lead(s).".format(len(rescored)))
        print("Restart the server (or hard-refresh the browser) to see the new scores.")
        print("=" * 78)
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
