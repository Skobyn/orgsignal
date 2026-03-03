# orgsignal/repo_analyzer.py
"""
Analyzes a set of repos to extract:
- Tech stack (languages + detected frameworks)
- Team activity level (commit recency)
- Pain signals (from issues, READMEs, stale PRs)
- Growth signals (new contributors, recent pushes)
"""

from datetime import datetime, timezone
from collections import Counter


# Framework detection patterns in repo names, topics, and README content
FRAMEWORK_SIGNALS = {
    "React": ["react", "nextjs", "next.js", "vite"],
    "Vue": ["vue", "nuxt"],
    "Angular": ["angular"],
    "Django": ["django"],
    "FastAPI": ["fastapi", "fast-api"],
    "Flask": ["flask"],
    "Rails": ["rails", "ruby-on-rails"],
    "Laravel": ["laravel"],
    "Spring": ["spring-boot", "springboot"],
    "Node/Express": ["express", "nodejs", "node.js"],
    "Kubernetes": ["kubernetes", "k8s", "helm"],
    "Terraform": ["terraform", "iac"],
    "dbt": ["dbt", "data-build-tool"],
    "Airflow": ["airflow"],
    "Kafka": ["kafka"],
    "GraphQL": ["graphql", "apollo"],
    "tRPC": ["trpc"],
    "Prisma": ["prisma"],
    "Supabase": ["supabase"],
    "Stripe": ["stripe"],
}

PAIN_LABELS = {
    "bug", "bug-fix", "tech-debt", "technical-debt", "help wanted",
    "help-wanted", "good first issue", "needs-work", "broken",
    "regression", "performance", "security", "scalability",
}


def analyze_repos(repos: list[dict]) -> dict:
    """
    Given a list of repo objects from the GitHub API, extract
    structured intelligence about the org.
    """
    if not repos:
        return {}

    # --- Language analysis ---
    lang_counter = Counter()
    for repo in repos:
        lang = repo.get("language")
        if lang:
            lang_counter[lang] += 1

    top_languages = [lang for lang, _ in lang_counter.most_common(5)]

    # --- Framework detection ---
    detected_frameworks = set()
    for repo in repos:
        name = (repo.get("name") or "").lower()
        description = (repo.get("description") or "").lower()
        topics = [t.lower() for t in repo.get("topics", [])]

        all_signals = f"{name} {description} {' '.join(topics)}"

        for framework, keywords in FRAMEWORK_SIGNALS.items():
            if any(kw in all_signals for kw in keywords):
                detected_frameworks.add(framework)

    # --- Activity analysis ---
    pushed_dates = []
    for repo in repos:
        pushed = repo.get("pushed_at")
        if pushed:
            try:
                dt = datetime.fromisoformat(pushed.replace("Z", "+00:00"))
                pushed_dates.append(dt)
            except Exception:
                pass

    now = datetime.now(timezone.utc)
    activity_level = "Unknown"
    days_since_last_push = None

    if pushed_dates:
        most_recent = max(pushed_dates)
        days_since_last_push = (now - most_recent).days

        if days_since_last_push <= 7:
            activity_level = "Very High"
        elif days_since_last_push <= 30:
            activity_level = "High"
        elif days_since_last_push <= 90:
            activity_level = "Medium"
        elif days_since_last_push <= 365:
            activity_level = "Low"
        else:
            activity_level = "Inactive"

    # --- Size signals ---
    total_stars = sum(r.get("stargazers_count", 0) for r in repos)
    total_forks = sum(r.get("forks_count", 0) for r in repos)
    open_issues_total = sum(r.get("open_issues_count", 0) for r in repos)

    # --- Top repo by stars (flagship product) ---
    flagship = max(repos, key=lambda r: r.get("stargazers_count", 0), default=None)

    # --- Extract repo descriptions for Claude ---
    repo_summaries = []
    for repo in repos[:6]:  # Top 6 most recently active
        desc = repo.get("description") or "No description"
        name = repo.get("name", "")
        topics = repo.get("topics", [])
        repo_summaries.append({
            "name": name,
            "description": desc,
            "language": repo.get("language"),
            "stars": repo.get("stargazers_count", 0),
            "topics": topics,
            "open_issues": repo.get("open_issues_count", 0),
        })

    return {
        "top_languages": top_languages,
        "detected_frameworks": sorted(detected_frameworks),
        "activity_level": activity_level,
        "days_since_last_push": days_since_last_push,
        "total_stars": total_stars,
        "total_forks": total_forks,
        "open_issues_total": open_issues_total,
        "flagship_repo": flagship.get("name") if flagship else None,
        "flagship_description": flagship.get("description") if flagship else None,
        "repo_summaries": repo_summaries,
    }


def extract_issue_signals(issues: list[dict]) -> list[dict]:
    """
    Extract pain signal data from open issues.
    Returns structured issue summaries for Claude.
    """
    signals = []
    for issue in issues:
        labels = [l.get("name", "").lower() for l in issue.get("labels", [])]
        is_pain_signal = bool(PAIN_LABELS.intersection(set(labels)))

        signals.append({
            "title": issue.get("title", ""),
            "labels": labels,
            "is_pain_signal": is_pain_signal,
            "age_days": _days_since(issue.get("created_at")),
            "comments": issue.get("comments", 0),
        })

    return signals


def _days_since(iso_date_str: str) -> int:
    """How many days since an ISO date string."""
    if not iso_date_str:
        return 0
    try:
        dt = datetime.fromisoformat(iso_date_str.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - dt).days
    except Exception:
        return 0
