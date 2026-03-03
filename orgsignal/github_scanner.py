# orgsignal/github_scanner.py
"""
Discovers and fetches GitHub organizations matching a target ICP.
Uses the GitHub Search API and Organizations API — both free and public.
"""

import time
import requests
from typing import Optional


class GitHubScanner:
    BASE_URL = "https://api.github.com"

    def __init__(self, token: str):
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })

    def _get(self, endpoint: str, params: dict = None) -> dict:
        """Rate-limited GET with automatic retry on 429."""
        url = f"{self.BASE_URL}{endpoint}"
        for attempt in range(3):
            resp = self.session.get(url, params=params)
            if resp.status_code == 429:
                retry_after = int(resp.headers.get("Retry-After", 60))
                print(f"  Rate limited — waiting {retry_after}s...")
                time.sleep(retry_after)
                continue
            resp.raise_for_status()
            time.sleep(0.3)  # Polite delay between all calls
            return resp.json()
        raise Exception(f"Failed after 3 attempts: {endpoint}")

    def search_repos_by_topic(
        self,
        topics: list[str],
        languages: list[str] = None,
        min_stars: int = 5,
        max_results: int = 100,
    ) -> list[dict]:
        """
        Find repos matching topics + languages.
        We use repos as entry points to discover their parent orgs.
        """
        query_parts = [f"topic:{t}" for t in topics]
        if languages:
            lang_query = " OR ".join(f"language:{l}" for l in languages)
            query_parts.append(f"({lang_query})")
        query_parts.append(f"stars:>={min_stars}")

        query = " ".join(query_parts)
        results = []
        page = 1

        while len(results) < max_results:
            data = self._get("/search/repositories", params={
                "q": query,
                "sort": "updated",
                "order": "desc",
                "per_page": 30,
                "page": page,
            })

            items = data.get("items", [])
            if not items:
                break

            results.extend(items)
            page += 1

            if len(data.get("items", [])) < 30:
                break  # Last page

        return results[:max_results]

    def get_org(self, org_name: str) -> Optional[dict]:
        """Fetch full org metadata."""
        try:
            return self._get(f"/orgs/{org_name}")
        except Exception:
            return None

    def get_org_repos(self, org_name: str, max_repos: int = 10) -> list[dict]:
        """
        Get the most recently active repos for an org.
        Sorted by pushed_at so we see what they're actively working on.
        """
        try:
            data = self._get(f"/orgs/{org_name}/repos", params={
                "type": "public",
                "sort": "pushed",
                "per_page": max_repos,
            })
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def get_repo_contributors(self, org: str, repo: str, max: int = 20) -> list[dict]:
        """Get top contributors for a repo."""
        try:
            return self._get(f"/repos/{org}/{repo}/contributors", params={
                "per_page": max,
                "anon": False,
            })
        except Exception:
            return []

    def get_repo_issues(self, org: str, repo: str, max: int = 10) -> list[dict]:
        """
        Fetch open issues — these are pain points in the team's own words.
        Issues with labels like 'bug', 'help wanted', 'tech-debt' are gold.
        """
        try:
            return self._get(f"/repos/{org}/{repo}/issues", params={
                "state": "open",
                "sort": "updated",
                "per_page": max,
            })
        except Exception:
            return []

    def get_user(self, username: str) -> Optional[dict]:
        """Get user profile — for identifying decision makers."""
        try:
            return self._get(f"/users/{username}")
        except Exception:
            return None
