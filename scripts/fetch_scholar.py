"""
Step 1: Google Scholar profile → papers list
Output: data/profiles/{author_id}.json
"""

import argparse
import json
import re
import time
from pathlib import Path

from scholarly import scholarly

DATA_DIR = Path(__file__).parent.parent / "data" / "profiles"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def fetch(profile_url: str, max_papers: int = 8) -> dict:
    match = re.search(r"user=([^&]+)", profile_url)
    if not match:
        raise ValueError("Cannot parse Google Scholar user ID from URL")
    author_id = match.group(1)

    print(f"Fetching profile for user ID: {author_id}")
    author = scholarly.search_author_id(author_id)
    author = scholarly.fill(author, sections=["basics", "publications"])

    pubs = []
    for pub in author.get("publications", []):
        filled = scholarly.fill(pub)
        title = filled.get("bib", {}).get("title", "")
        doi   = filled.get("bib", {}).get("doi", "")
        cites = filled.get("num_citations", 0)
        if title:
            pubs.append({"title": title, "doi": doi, "citations": cites})
        time.sleep(0.5)

    pubs.sort(key=lambda x: x["citations"], reverse=True)
    pubs = pubs[:max_papers]

    result = {
        "author_id": author_id,
        "author": {
            "name":        author.get("name", ""),
            "affiliation": author.get("affiliation", ""),
            "h_index":     author.get("hindex", 0),
            "interests":   author.get("interests", []),
        },
        "papers": pubs,
    }

    out = DATA_DIR / f"{author_id}.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved → {out}")
    print(f"  Author: {result['author']['name']}, h-index: {result['author']['h_index']}")
    print(f"  Top papers: {len(pubs)}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url",  required=True, help="Google Scholar profile URL")
    parser.add_argument("--max",  type=int, default=8, help="Max papers to fetch")
    args = parser.parse_args()
    fetch(args.url, args.max)
