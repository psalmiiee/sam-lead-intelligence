#!/usr/bin/env python3
"""
Reassess 7 pitchable leads for tomorrow's mailing and generate detailed records.

Usage: python resend_7_leads.py
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import httpx

API_URL = "http://127.0.0.1:8000"

PITCHABLE_IDS = [45, 134, 137, 145, 151, 171, 176]

def get_lead(lead_id: int) -> dict:
    """Fetch lead data from the API."""
    with httpx.Client(timeout=30.0) as client:
        resp = client.get(f"{API_URL}/api/leads/{lead_id}")
        resp.raise_for_status()
        return resp.json()

def reassess_lead(lead_id: int) -> dict:
    """Re-assess a lead's website."""
    with httpx.Client(timeout=60.0) as client:
        resp = client.post(f"{API_URL}/api/leads/{lead_id}/reassess")
        resp.raise_for_status()
        return resp.json()

def generate_outreach(lead_id: int) -> dict:
    """Generate a fresh outreach email draft for a lead."""
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(f"{API_URL}/api/leads/{lead_id}/draft-outreach")
        resp.raise_for_status()
        return resp.json()

def main():
    records_dir = Path(__file__).parent / "resend_records"
    records_dir.mkdir(exist_ok=True)

    records = []

    print("=== REASSESSING 7 PITCHABLE LEADS FOR TOMORROW'S MAILING ===\n")

    for lead_id in PITCHABLE_IDS:
        print(f"Processing Lead ID {lead_id}...")

        try:
            # Get current lead data
            lead = get_lead(lead_id)
            print(f"  Current: {lead['company_name']}")
            print(f"  Website: {lead.get('website_url', 'N/A')}")

            # Re-assess
            print("  Re-assessing website...")
            reassessed = reassess_lead(lead_id)
            print(f"  Assessment: has_website={reassessed.get('has_website')}, "
                  f"has_ssl={reassessed.get('has_ssl')}, "
                  f"perf={reassessed.get('performance_score')}")

            # Generate fresh outreach draft
            print("  Generating email draft...")
            updated = generate_outreach(lead_id)

            # Get the final lead state
            final_lead = get_lead(lead_id)

            # Create record
            record = {
                "lead_id": lead_id,
                "company_name": final_lead.get("company_name"),
                "website_url": final_lead.get("website_url"),
                "assessed_at": final_lead.get("assessed_at"),
                "findings": final_lead.get("assessment_findings", []),
                "tool_notes": final_lead.get("assessment_tool_notes", []),
                "email_subject": final_lead.get("outreach_email_subject"),
                "email_body": final_lead.get("outreach_email_body"),
                "recorded_at": datetime.now().isoformat()
            }
            records.append(record)

            # Save individual record
            record_file = records_dir / f"lead_{lead_id}_record.json"
            with open(record_file, "w") as f:
                json.dump(record, f, indent=2, default=str)
            print(f"  Saved: {record_file}\n")

        except Exception as e:
            print(f"  ERROR: {e}\n")
            records.append({
                "lead_id": lead_id,
                "error": str(e)
            })

    # Save combined record
    combined_file = records_dir / "all_7_leads_resend.json"
    with open(combined_file, "w") as f:
        json.dump(records, f, indent=2, default=str)

    print(f"\n=== SUMMARY ===")
    print(f"Records saved to: {records_dir}")
    print(f"Combined file: {combined_file}")
    print(f"\nTotal leads processed: {len(records)}")
    print(f"Successful: {sum(1 for r in records if 'error' not in r)}")

if __name__ == "__main__":
    main()