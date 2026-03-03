# orgsignal/output_handler.py
"""
Writes enriched lead records to CSV or JSON.
CSV format is designed to import directly into HubSpot, Airtable, or Google Sheets.
"""

import csv
import json
import os
from datetime import datetime


OUTPUT_DIR = "output"


def write_output(leads: list[dict], format: str = "csv") -> str:
    """Write leads to file and return the output path."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")

    if format == "json":
        return _write_json(leads, timestamp)
    else:
        return _write_csv(leads, timestamp)


def _write_csv(leads: list[dict], timestamp: str) -> str:
    filename = os.path.join(OUTPUT_DIR, f"orgsignal_leads_{timestamp}.csv")

    fieldnames = [
        "org_name",
        "org_url",
        "website",
        "location",
        "prospect_score",
        "team_size_estimate",
        "activity_level",
        "primary_stack",
        "detected_frameworks",
        "contact_name",
        "contact_role",
        "contact_github",
        "contact_email",
        "contact_website",
        "pain_point_1",
        "pain_point_2",
        "pain_point_3",
        "trigger",
        "email_subject",
        "email_body",
        "reasoning",
    ]

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for lead in leads:
            s = lead.get("synthesis", {})
            stack = lead.get("stack", {})
            contact = s.get("best_contact", {})
            pain_points = s.get("pain_points", [])
            email = s.get("outreach_email", {})

            writer.writerow({
                "org_name": lead.get("org_name", ""),
                "org_url": lead.get("org_url", ""),
                "website": lead.get("website", ""),
                "location": lead.get("location", ""),
                "prospect_score": s.get("prospect_score", ""),
                "team_size_estimate": s.get("team_size_estimate", ""),
                "activity_level": stack.get("activity_level", ""),
                "primary_stack": ", ".join(stack.get("top_languages", [])),
                "detected_frameworks": ", ".join(stack.get("detected_frameworks", [])),
                "contact_name": contact.get("name", ""),
                "contact_role": contact.get("role_guess", ""),
                "contact_github": contact.get("github", ""),
                "contact_email": contact.get("email", "") or "",
                "contact_website": contact.get("website", "") or "",
                "pain_point_1": pain_points[0] if len(pain_points) > 0 else "",
                "pain_point_2": pain_points[1] if len(pain_points) > 1 else "",
                "pain_point_3": pain_points[2] if len(pain_points) > 2 else "",
                "trigger": s.get("trigger", ""),
                "email_subject": email.get("subject", ""),
                "email_body": email.get("body", ""),
                "reasoning": s.get("reasoning", ""),
            })

    return filename


def _write_json(leads: list[dict], timestamp: str) -> str:
    filename = os.path.join(OUTPUT_DIR, f"orgsignal_leads_{timestamp}.json")
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(leads, f, indent=2, default=str)
    return filename
