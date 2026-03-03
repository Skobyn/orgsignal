# orgsignal/main.py
"""
OrgSignal — Main Orchestrator

Ties together:
  1. GitHub org discovery (by topic/language)
  2. Repo + stack analysis
  3. Contributor / decision maker identification
  4. Claude synthesis (lead record + email)
  5. CSV / JSON output

Configure your ICP in config.yaml before running.
"""

import os
import time
import yaml
from dotenv import load_dotenv
from datetime import datetime
from collections import defaultdict

from orgsignal.github_scanner import GitHubScanner
from orgsignal.repo_analyzer import analyze_repos, extract_issue_signals
from orgsignal.contributor_finder import find_decision_makers
from orgsignal.claude_synthesizer import synthesize_lead
from orgsignal.output_handler import write_output

load_dotenv()


def load_config(path: str = "config.yaml") -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def run(config_path: str = "config.yaml"):
    config = load_config(config_path)
    search_cfg = config["search"]
    company_cfg = config["your_company"]
    output_cfg = config.get("output", {})

    min_score = output_cfg.get("min_score", 6)
    output_format = output_cfg.get("format", "csv")

    print(f"\n🔭 OrgSignal starting...")
    print(f"   ICP: {company_cfg['name']}")
    print(f"   Topics: {search_cfg.get('topics', [])}")
    print(f"   Min score to output: {min_score}/10\n")

    github = GitHubScanner(token=os.environ["GITHUB_TOKEN"])

    # --- Step 1: Discover repos matching ICP ---
    print("📡 Searching GitHub for matching repos...")
    repos = github.search_repos_by_topic(
        topics=search_cfg.get("topics", []),
        languages=search_cfg.get("languages"),
        min_stars=search_cfg.get("min_stars", 5),
        max_results=search_cfg.get("max_results", 100),
    )
    print(f"   Found {len(repos)} repos\n")

    # --- Step 2: Deduplicate to unique orgs ---
    # Many repos will belong to the same org — we want one lead per org
    orgs_seen = set()
    org_queue = []

    for repo in repos:
        owner = repo.get("owner", {})
        if owner.get("type") == "Organization":
            org_name = owner.get("login", "")
            if org_name and org_name not in orgs_seen:
                orgs_seen.add(org_name)
                org_queue.append(org_name)

    # Filter by contributor count bounds
    min_contributors = search_cfg.get("min_contributors", 3)
    max_contributors = search_cfg.get("max_contributors", 150)

    print(f"🏢 Processing {len(org_queue)} unique orgs...\n")

    qualified_leads = []

    for org_name in org_queue:
        print(f"  → {org_name}")

        try:
            # Fetch full org profile
            org = github.get_org(org_name)
            if not org:
                print(f"    ✗ Org not found")
                continue

            # Contributor count filter (public_members is a rough proxy)
            public_repos = org.get("public_repos", 0)
            if public_repos < 1:
                print(f"    ✗ No public repos")
                continue

            # Fetch active repos
            org_repos = github.get_org_repos(org_name, max_repos=8)
            if not org_repos:
                print(f"    ✗ No accessible repos")
                continue

            # Analyze tech stack + activity
            stack = analyze_repos(org_repos)

            if stack.get("activity_level") == "Inactive":
                print(f"    ✗ Inactive org — skipping")
                continue

            # Pull issue signals from flagship repo
            flagship = stack.get("flagship_repo")
            issues = []
            if flagship:
                raw_issues = github.get_repo_issues(org_name, flagship, max=10)
                issues = extract_issue_signals(raw_issues)

            # Find decision makers
            decision_makers = find_decision_makers(github, org_name, org_repos, max_people=5)

            # Claude synthesis
            synthesis = synthesize_lead(
                org=org,
                stack_analysis=stack,
                issue_signals=issues,
                decision_makers=decision_makers,
                company_config=company_cfg,
            )

            score = synthesis.get("prospect_score", 0)
            print(f"    Score: {score}/10 — {synthesis.get('reasoning', '')[:80]}...")

            if score >= min_score:
                qualified_leads.append({
                    "org_name": org_name,
                    "org_url": f"https://github.com/{org_name}",
                    "website": org.get("blog") or "",
                    "location": org.get("location") or "",
                    "stack": stack,
                    "synthesis": synthesis,
                })
                print(f"    ✓ Qualified!")

        except Exception as e:
            print(f"    ✗ Error: {e}")

        # Polite pause between orgs
        time.sleep(1.0)

    print(f"\n✅ {len(qualified_leads)} qualified leads (score ≥ {min_score})")

    if qualified_leads:
        output_file = write_output(qualified_leads, format=output_format)
        print(f"📄 Output: {output_file}\n")
    else:
        print("No leads met the minimum score threshold. Try lowering min_score in config.yaml.\n")

    return qualified_leads


if __name__ == "__main__":
    run()
