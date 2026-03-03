# orgsignal/claude_synthesizer.py
"""
Uses Claude to synthesize a complete lead record from raw GitHub intelligence.

Claude receives:
- Org metadata (size, location, website)
- Tech stack analysis
- Top repo summaries
- Open issue pain signals
- Decision maker profiles

Claude returns:
- Prospect score (1-10)
- Pain points (3, inferred from real data)
- Best contact to target
- Outreach trigger (specific, not generic)
- Personalized email draft
"""

import json
import anthropic

_client = None


def _get_client():
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def build_system_prompt(company_config: dict) -> str:
    return f"""You are a B2B sales intelligence analyst for {company_config['name']}.

{company_config['name']} sells: {company_config['description']}
Pitch: {company_config['pitch']}

You analyze GitHub organizations to identify B2B prospects and draft outreach emails.

CRITICAL RULES:
- Score honestly. Most orgs will be 3-5/10. Reserve 8-10 for genuinely strong fits.
- Pain points must come directly from the GitHub data (issues, tech choices, repo state).
  Never invent pain points. If there's no signal, say so.
- The outreach email must reference something SPECIFIC from their GitHub.
  Generic emails are useless. If you can't find a specific angle, say the prospect score is low.
- The email should sound like it came from a human who did their homework.
  No AI-speak. No "I hope this finds you well." No fluff.

Return ONLY valid JSON. No markdown fences. No explanation outside the JSON."""


USER_PROMPT_TEMPLATE = """
Analyze this GitHub organization as a potential B2B prospect.

=== ORG PROFILE ===
Name: {org_name}
Description: {org_description}
Website: {website}
Location: {location}
Public Repos: {public_repos}
Followers: {followers}

=== TECH STACK ===
Languages: {languages}
Detected Frameworks: {frameworks}
Activity Level: {activity_level}
Days Since Last Push: {days_since_push}
Total Stars: {total_stars}
Open Issues: {open_issues_total}
Flagship Repo: {flagship_repo} — {flagship_description}

=== TOP REPOS ===
{repo_summaries}

=== OPEN ISSUE SIGNALS ===
{issue_signals}

=== POTENTIAL DECISION MAKERS ===
{decision_makers}

=== YOUR TASK ===
Return this exact JSON:
{{
  "is_good_prospect": true/false,
  "prospect_score": 1-10,
  "reasoning": "2-3 sentences explaining the score. Be specific about what drove it.",
  "team_size_estimate": "X-Y people (based on contributor data)",
  "best_contact": {{
    "name": "person's real name or GitHub login",
    "role_guess": "what role they likely hold based on bio + contributions",
    "github": "their github URL",
    "email": "their email if public, else null",
    "website": "their website if listed, else null",
    "outreach_angle": "what specific angle to use with this person"
  }},
  "pain_points": [
    "Pain point 1 — grounded in specific GitHub evidence",
    "Pain point 2 — grounded in specific GitHub evidence",
    "Pain point 3 — grounded in specific GitHub evidence"
  ],
  "trigger": "The ONE specific thing from their GitHub that makes now a good time to reach out",
  "outreach_email": {{
    "subject": "Subject line — specific, not generic",
    "body": "3-4 sentence email. Reference something SPECIFIC from their repos or issues. End with a soft CTA. Sound human."
  }}
}}
"""


def synthesize_lead(
    org: dict,
    stack_analysis: dict,
    issue_signals: list[dict],
    decision_makers: list[dict],
    company_config: dict,
) -> dict:
    """
    Generate a complete lead record from GitHub intelligence using Claude.
    """

    # Format repo summaries for the prompt
    repo_text = "\n".join([
        f"- {r['name']} ({r.get('language', 'unknown')}): {r['description']} "
        f"[{r['stars']} stars, {r['open_issues']} open issues, topics: {', '.join(r.get('topics', [])[:4])}]"
        for r in stack_analysis.get("repo_summaries", [])
    ]) or "No repo details available"

    # Format issue signals
    pain_issues = [i for i in issue_signals if i.get("is_pain_signal")]
    issue_text = "\n".join([
        f"- \"{i['title']}\" [labels: {', '.join(i['labels']) or 'none'}, "
        f"age: {i['age_days']} days, comments: {i['comments']}]"
        for i in (pain_issues or issue_signals)[:6]
    ]) or "No open issues found"

    # Format decision makers
    dm_text = "\n".join([
        f"- {dm['name']} (@{dm['login']}): {dm['bio'] or 'No bio'} "
        f"| Company: {dm['company'] or 'N/A'} "
        f"| Email: {dm['email'] or 'not public'} "
        f"| Website: {dm['website'] or 'none'} "
        f"| Contributions: {dm['contributions']}"
        for dm in decision_makers[:4]
    ]) or "No contributor data available"

    prompt = USER_PROMPT_TEMPLATE.format(
        org_name=org.get("login", ""),
        org_description=org.get("description") or "No description",
        website=org.get("blog") or "Not listed",
        location=org.get("location") or "Not listed",
        public_repos=org.get("public_repos", 0),
        followers=org.get("followers", 0),
        languages=", ".join(stack_analysis.get("top_languages", [])) or "Unknown",
        frameworks=", ".join(stack_analysis.get("detected_frameworks", [])) or "None detected",
        activity_level=stack_analysis.get("activity_level", "Unknown"),
        days_since_push=stack_analysis.get("days_since_last_push", "Unknown"),
        total_stars=stack_analysis.get("total_stars", 0),
        open_issues_total=stack_analysis.get("open_issues_total", 0),
        flagship_repo=stack_analysis.get("flagship_repo", "N/A"),
        flagship_description=stack_analysis.get("flagship_description") or "N/A",
        repo_summaries=repo_text,
        issue_signals=issue_text,
        decision_makers=dm_text,
    )

    response = _get_client().messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1200,
        system=build_system_prompt(company_config),
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text.strip()

    # Strip markdown fences if model adds them despite instructions
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    return json.loads(raw)
