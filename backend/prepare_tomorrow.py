import sys
sys.path.insert(0, '.')

from db.database import get_db
from db.models import Lead
from modules import outreach

# Leads to prepare for tomorrow
leads_to_update = [
    (134, "Max Wiley & Co.", None),
    (145, "Crayford and Abbs Ltd", None),
    (182, "CollegeTown Properties", "Lauren Roberts"),
    (114, "Puckator", "Matt Shaw"),
]

db = next(get_db())

for lead_id, company_name, contact_name in leads_to_update:
    lead = db.get(Lead, lead_id)
    if not lead or lead.suppressed:
        continue

    # Draft fresh using updated outreach module with two-error rule
    findings = lead.assessment_findings or []
    finding_texts = []
    if findings:
        for f in findings:
            if isinstance(f, dict):
                finding_texts.append(f.get('label', '') + ': ' + f.get('detail', ''))
            else:
                finding_texts.append(str(f))

    result = outreach.draft_outreach_email(
        company_name=company_name,
        contact_first_name=contact_name.split()[0] if contact_name else None,
        has_website=lead.has_website,
        assessment_issues=finding_texts,
        sender_name='Samuel Ajayi',
        sender_physical_address='General Hospital, Omu-Aran 251103, Kwara, Nigeria',
        unsubscribe_base_url=None,
    )

    lead.outreach_email_subject = result['subject']
    lead.outreach_email_body = result['body']
    db.commit()
    print("Prepared: {} (ID: {}) - {}".format(company_name, lead_id, result['subject']))

db.close()
print("Done!")