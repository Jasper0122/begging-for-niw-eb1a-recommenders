"""
GitHub path — standalone recommender finder for developers/engineers
without academic papers.

Finds people who genuinely engaged with your GitHub repos:
  - Stargazers (starred your repo)
  - External contributors (opened PRs or issues)
  - Fork owners who made actual commits

Scores by developer credibility:
  - Company tier (FAANG/well-known > startup > university > none)
  - Follower count (developer reputation proxy)
  - Engagement depth (PR contributor > issue opener > stargazer)

No OpenAlex, no fake h-index. Pure GitHub signal.

Output: data/profiles/{github_user}_github.json

Requires: GITHUB_TOKEN env var (free, read-only)
  github.com/settings/tokens → Generate new token → check 'public_repo'

Run:
  python scripts/fetch_github_citations.py --github-user yourname --author-name "Your Name"
"""

import argparse
import json
import os
import time
from pathlib import Path

import requests

DATA_DIR   = Path(__file__).parent.parent / "data" / "profiles"
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "output"
DATA_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
HEADERS = {"Authorization": f"Bearer {GITHUB_TOKEN}",
           "Accept": "application/vnd.github+json"} if GITHUB_TOKEN else {}

# Companies considered high-credibility for USCIS purposes
TIER1_COMPANIES = {
    "google", "meta", "microsoft", "apple", "amazon", "netflix", "openai",
    "anthropic", "deepmind", "nvidia", "intel", "ibm", "oracle", "salesforce",
    "uber", "airbnb", "stripe", "databricks", "snowflake", "palantir",
    "spacex", "tesla", "twitter", "x", "linkedin", "adobe", "vmware",
    "github", "gitlab", "hashicorp", "elastic", "mongodb", "confluent",
}
TIER2_COMPANIES = {
    "university", "college", "institute", "lab", "research", "university",
    "mit", "stanford", "berkeley", "cmu", "caltech", "harvard",
}


def gh(url: str, params: dict = None) -> list | dict | None:
    r = requests.get(url, headers=HEADERS, params=params, timeout=10)
    if r.status_code == 403:
        print("  [!] GitHub rate limit hit — set GITHUB_TOKEN env var for higher limits")
        return None
    if r.status_code != 200:
        return None
    return r.json()


def get_user_repos(github_user: str) -> list[dict]:
    data = gh(f"https://api.github.com/users/{github_user}/repos",
              params={"per_page": 100, "sort": "stargazers"})
    if not data:
        return []
    repos = [r for r in data if not r.get("fork")]  # exclude forked repos
    repos.sort(key=lambda x: x.get("stargazers_count", 0), reverse=True)
    return repos[:10]


def get_stargazers(owner: str, repo: str, limit: int = 100) -> list[str]:
    """Returns list of login names who starred the repo."""
    data = gh(f"https://api.github.com/repos/{owner}/{repo}/stargazers",
              params={"per_page": min(limit, 100)})
    if not data:
        return []
    return [u["login"] for u in data if u.get("login")]


def get_contributors(owner: str, repo: str) -> list[str]:
    """External contributors who submitted PRs/commits."""
    data = gh(f"https://api.github.com/repos/{owner}/{repo}/contributors",
              params={"per_page": 50})
    if not data:
        return []
    return [u["login"] for u in data
            if u.get("login") and u["login"].lower() != owner.lower()]


def get_issue_authors(owner: str, repo: str) -> list[str]:
    """People who opened issues (external engagement)."""
    data = gh(f"https://api.github.com/repos/{owner}/{repo}/issues",
              params={"state": "all", "per_page": 50})
    if not data:
        return []
    logins = set()
    for issue in data:
        user = issue.get("user", {})
        login = user.get("login", "")
        if login and login.lower() != owner.lower() and "[bot]" not in login:
            logins.add(login)
    return list(logins)


def get_github_profile(login: str) -> dict:
    data = gh(f"https://api.github.com/users/{login}")
    if not data:
        return {}
    return {
        "login":     login,
        "name":      data.get("name", "") or login,
        "company":   (data.get("company", "") or "").strip().lstrip("@"),
        "location":  data.get("location", "") or "",
        "bio":       data.get("bio", "") or "",
        "followers": data.get("followers", 0),
        "public_repos": data.get("public_repos", 0),
        "github_url": data.get("html_url", f"https://github.com/{login}"),
        "blog":       data.get("blog", "") or "",
    }


def company_tier(company: str) -> int:
    if not company:
        return 0
    c = company.lower()
    if any(t in c for t in TIER1_COMPANIES):
        return 3
    if any(t in c for t in TIER2_COMPANIES):
        return 2
    if len(company) > 2:
        return 1
    return 0


def score_candidate(candidate: dict) -> float:
    s = 0
    # Engagement depth
    depth = candidate.get("engagement", "star")
    if depth == "contributor":
        s += 30
    elif depth == "issue":
        s += 20
    elif depth == "star":
        s += 10

    # Followers (developer reputation)
    followers = candidate.get("followers", 0)
    s += min(followers // 20, 25)   # capped at 25 pts

    # Company tier
    tier = company_tier(candidate.get("company", ""))
    s += tier * 10                  # 0/10/20/30 pts

    # Has name (not just anonymous login)
    if candidate.get("name") and candidate["name"] != candidate.get("login"):
        s += 5

    # Multiple repos used
    if candidate.get("repo_count", 1) >= 2:
        s += 10

    return round(s, 1)


def save_tracker(candidates: list[dict], github_user: str, author_name: str) -> None:
    lines = [
        f"# Recommender Tracker — {author_name} (GitHub path)\n",
        f"_Top {len(candidates)} candidates from github.com/{github_user}_\n",
        "---\n",
    ]
    for i, c in enumerate(candidates, 1):
        tier_label = ["", "[company]", "[university]", "[TIER1]"][
            min(company_tier(c.get("company", "")), 3)]
        lines += [
            f"## {i}. {c.get('name', c.get('login', ''))}  (Score: {c.get('score', 0)})",
            f"**GitHub:** {c.get('github_url', '')}  ",
            f"**Company:** {c.get('company', '—')} {tier_label}  ",
            f"**Followers:** {c.get('followers', 0)}  ",
            f"**Engagement:** {c.get('engagement', '?')} in {', '.join(c.get('repos', [])[:3])}  ",
            "- [ ] Contacted  - [ ] Replied  - [ ] Agreed\n",
            "---\n",
        ]
    out = OUTPUT_DIR / f"{github_user}_github_tracker.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Tracker --> {out}")


def run(github_user: str, author_name: str) -> list[dict]:
    print(f"\nFetching repos for github.com/{github_user}")
    if not GITHUB_TOKEN:
        print("  [!] No GITHUB_TOKEN set — rate limited to 60 req/hr")
        print("      Set it: $env:GITHUB_TOKEN = 'your_token'")

    repos = get_user_repos(github_user)
    if not repos:
        print("  No repos found.")
        return []

    # Show repos
    print(f"  Found {len(repos)} original repos:")
    for r in repos:
        print(f"    {r['name']:30} {r.get('stargazers_count',0):4} stars  "
              f"{r.get('forks_count',0):3} forks")

    # Collect candidates per repo
    all_people: dict[str, dict] = {}   # login → candidate

    for repo in repos:
        name  = repo["name"]
        stars = repo.get("stargazers_count", 0)
        if stars < 3:
            continue

        print(f"\n  {github_user}/{name} ({stars} stars)")

        # Contributors (highest engagement)
        contribs = get_contributors(github_user, name)
        print(f"    {len(contribs)} external contributors")
        for login in contribs:
            if login not in all_people:
                all_people[login] = {"login": login, "engagement": "contributor",
                                     "repo_count": 1, "repos": [name]}
            else:
                all_people[login]["repo_count"] += 1
                all_people[login]["repos"].append(name)
                if all_people[login]["engagement"] == "star":
                    all_people[login]["engagement"] = "contributor"
        time.sleep(0.3)

        # Issue authors
        issue_authors = get_issue_authors(github_user, name)
        print(f"    {len(issue_authors)} issue authors")
        for login in issue_authors:
            if login not in all_people:
                all_people[login] = {"login": login, "engagement": "issue",
                                     "repo_count": 1, "repos": [name]}
            else:
                all_people[login]["repo_count"] += 1
                if all_people[login]["engagement"] == "star":
                    all_people[login]["engagement"] = "issue"
        time.sleep(0.3)

        # Stargazers (lowest engagement, but most numerous)
        star_limit = min(50, stars)
        stargazers = get_stargazers(github_user, name, limit=star_limit)
        print(f"    {len(stargazers)} stargazers (sampled)")
        for login in stargazers:
            if login not in all_people:
                all_people[login] = {"login": login, "engagement": "star",
                                     "repo_count": 1, "repos": [name]}
            else:
                all_people[login]["repo_count"] += 1
        time.sleep(0.3)

    # Remove the repo owner
    all_people.pop(github_user.lower(), None)

    print(f"\nTotal unique people: {len(all_people)}")
    print("Enriching profiles (fetching GitHub user data)...")

    candidates = list(all_people.values())

    # Sort by engagement first to prioritize enriching best candidates
    engagement_order = {"contributor": 0, "issue": 1, "star": 2}
    candidates.sort(key=lambda x: (engagement_order.get(x["engagement"], 3),
                                   -x.get("repo_count", 1)))

    # Enrich top 80 (to find good candidates without too many API calls)
    enrich_limit = min(80, len(candidates))
    for i, c in enumerate(candidates[:enrich_limit]):
        if i % 20 == 0:
            print(f"  {i}/{enrich_limit}...")
        profile = get_github_profile(c["login"])
        c.update(profile)
        c["score"] = score_candidate(c)
        time.sleep(0.2)

    # Set score=0 for un-enriched candidates
    for c in candidates[enrich_limit:]:
        c["score"] = 0

    candidates.sort(key=lambda x: x["score"], reverse=True)

    # Save
    result = {
        "author_id":      github_user,
        "applicant_name": author_name,
        "source":         "github",
        "citing_authors": candidates,
    }
    out = DATA_DIR / f"{github_user}_github.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved --> {out}")

    # Print top 15
    print(f"\nTOP 15 CANDIDATES")
    print("-" * 65)
    for i, c in enumerate(candidates[:15], 1):
        tier_label = ["", "[company]", "[university]", "[TIER1]"][
            min(company_tier(c.get("company", "")), 3)]
        print(f"{i:2}. [{c.get('score',0):3}]  "
              f"followers={c.get('followers',0):4}  "
              f"{c.get('name', c.get('login',''))[:25]:25}  "
              f"{tier_label}")
        if c.get("company"):
            print(f"       Company:  {c['company']}")
        print(f"       GitHub:   {c.get('github_url','')}")
        print(f"       Engaged:  {c.get('engagement','?')} "
              f"({', '.join(c.get('repos',[])[:3])})")
        print()

    save_tracker(candidates[:15], github_user, author_name)
    return candidates[:15]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--github-user",  required=True)
    parser.add_argument("--author-name",  required=True)
    args = parser.parse_args()
    run(args.github_user, args.author_name)
