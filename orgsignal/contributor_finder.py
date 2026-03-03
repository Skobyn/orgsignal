# orgsignal/contributor_finder.py
"""
Identifies decision makers from GitHub contributor data.

The insight: top contributors at small-to-mid orgs are almost always
co-founders, CTOs, or VP Engs — the exact people who make vendor decisions.
Their GitHub profile often has their real name, location, company, and website.
"""

from orgsignal.github_scanner import GitHubScanner


# Keywords that suggest a decision-maker role
LEADERSHIP_BIO_SIGNALS = [
    "founder", "co-founder", "cto", "ceo", "vp", "head of",
    "director", "principal", "architect", "engineering lead",
    "tech lead", "staff engineer", "distinguished",
]


def find_decision_makers(
    scanner: GitHubScanner,
    org_name: str,
    repos: list[dict],
    max_people: int = 5,
) -> list[dict]:
    """
    Find top contributors across the org's active repos,
    then enrich each with their public GitHub profile.

    Returns a ranked list of likely decision makers.
    """
    # Aggregate contributor counts across repos
    contributor_scores: dict[str, int] = {}

    for repo in repos[:4]:  # Check top 4 most active repos
        repo_name = repo.get("name", "")
        contributors = scanner.get_repo_contributors(org_name, repo_name, max=10)

        for contributor in contributors:
            login = contributor.get("login", "")
            contributions = contributor.get("contributions", 0)
            if login and not _is_bot(login):
                contributor_scores[login] = contributor_scores.get(login, 0) + contributions

    if not contributor_scores:
        return []

    # Sort by total contribution count — these are the people who built it
    ranked = sorted(contributor_scores.items(), key=lambda x: x[1], reverse=True)

    decision_makers = []
    for login, contribution_count in ranked[:max_people * 2]:  # Fetch extra, filter down
        user = scanner.get_user(login)
        if not user:
            continue

        name = user.get("name") or login
        bio = (user.get("bio") or "").lower()
        company = user.get("company") or ""
        blog = user.get("blog") or ""
        location = user.get("location") or ""
        email = user.get("email") or ""  # Many devs make this public
        twitter = user.get("twitter_username") or ""
        followers = user.get("followers", 0)

        # Score leadership likelihood
        leadership_score = sum(
            1 for signal in LEADERSHIP_BIO_SIGNALS if signal in bio
        )

        # Bonus signals
        if followers > 500:
            leadership_score += 1  # Influential in the community
        if email:
            leadership_score += 2  # Reachable directly
        if blog:
            leadership_score += 1  # Has a web presence

        decision_makers.append({
            "login": login,
            "name": name,
            "bio": user.get("bio") or "",
            "company": company.lstrip("@"),
            "location": location,
            "email": email,
            "website": blog,
            "twitter": twitter,
            "github_url": f"https://github.com/{login}",
            "followers": followers,
            "contributions": contribution_count,
            "leadership_score": leadership_score,
        })

        if len(decision_makers) >= max_people:
            break

    # Re-sort by leadership signals first, then contribution count
    decision_makers.sort(
        key=lambda x: (x["leadership_score"], x["contributions"]),
        reverse=True,
    )

    return decision_makers


def _is_bot(login: str) -> bool:
    """Filter out obvious bots and automation accounts."""
    bot_signals = ["bot", "ci", "deploy", "actions", "dependabot", "renovate", "codecov"]
    login_lower = login.lower()
    return any(signal in login_lower for signal in bot_signals)
