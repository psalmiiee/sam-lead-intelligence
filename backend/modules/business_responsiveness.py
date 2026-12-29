"""
Business responsiveness scoring - helps identify prospects more likely to engage.

Businesses that are investing in digital presence but need help are:
1. Actively reachable (contact info found)
2. Have some digital footprint but issues to fix
3. In growth sectors with marketing budget

This module adds a "responsiveness score" (0-100) that combines:
- Contact info completeness (phone, social profiles)
- Website issues that need attention
- Industry growth potential
"""
import re
from datetime import datetime, timedelta


# Sectors known for higher engagement/response rates
ENGAGEMENT_FRIENDLY_INDUSTRIES = {
    "retail": 80,
    "professional services": 70,
    "hospitality": 65,
    "healthcare": 75,
    "automotive": 60,
    "construction & home services": 85,
    "beauty & wellness": 75,
    "fitness & recreation": 70,
    "food & beverage": 65,
    "pet services": 70,
    "financial services": 55,
    "education & training": 60,
}

# Scoring weights
CONTACT_INFO_WEIGHT = 40      # Having phone/social is a strong signal
WEBSITE_ISSUE_WEIGHT = 35     # Businesses with fixable website issues are engaged
INDUSTRY_WEIGHT = 25          # Some industries respond better to outreach


def score_business_responsiveness(
    phone: str | None,
    website_url: str | None,
    social_profiles: dict | None,
    has_website: bool | None,
    assessment_issues: list[str] | None,
    industry: str | None,
) -> int:
    """
    Scores how likely a business is to engage with outreach (0-100).
    
    Higher score = more likely to respond
    
    Factors:
    - Has working phone: +20-30 points
    - Has social profiles: +10-20 points
    - Has website with issues needing discussion: +15-35 points
    - Industry with known response rates: +0-85 points (multiplied by other factors)
    """
    score = 0
    
    # Contact info is key for responsiveness
    has_phone = bool(phone and str(phone).strip())
    has_socials = bool(social_profiles and len(social_profiles) > 0)
    
    if has_phone:
        score += 30
    if has_socials:
        score += min(20, len(social_profiles) * 5)  # Up to 5 points per social
    
    # Website with issues is a strong signal they're investing in online presence
    if has_website is True:  # Has an assessed website
        if assessment_issues:
            # Businesses with fixable issues are more likely to engage
            issue_count = len([i for i in assessment_issues if not i.startswith("PageSpeed")])
            score += min(35, issue_count * 10)
    elif has_website is False:  # Confirmed no website
        # Businesses without any website are high priority
        score += 25
    
    # Industry factor (some industries respond better to digital outreach)
    industry_factor = ENGAGEMENT_FRIENDLY_INDUSTRIES.get(industry.lower() if industry else "", 50)
    score = int(score * (industry_factor / 100) + (100 - industry_factor) * 0.5)
    
    return min(100, max(0, score))


def get_responsiveness_tier(score: int) -> str:
    """Convert responsiveness score to a tier label."""
    if score >= 70:
        return "High"
    elif score >= 40:
        return "Medium"
    else:
        return "Low"


def should_prioritize_for_outreach(
    phone: str | None,
    social_profiles: dict | None,
    has_website: bool | None,
    industry: str | None,
    min_responsiveness: int = 40,
) -> bool:
    """
    Quick check if a lead should be prioritized for outreach.
    
    Returns True if the lead has reasonable contact info and is in an 
    industry that typically responds well.
    """
    # Must have some way to contact them
    has_contact = bool(phone or (social_profiles and len(social_profiles) > 0))
    
    # Check industry
    industry_score = ENGAGEMENT_FRIENDLY_INDUSTRIES.get(
        industry.lower() if industry else "", 
        50
    )
    
    return has_contact and industry_score >= 40

