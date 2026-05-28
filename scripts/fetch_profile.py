"""
Step 1 (v2): Multi-path profile fetcher
Replaces fetch_scholar.py — supports academic AND non-academic applicants.

Three input modes:
  A. Google Scholar URL  → papers via scholarly + OpenAlex
  B. Name search         → papers via OpenAlex directly (no Scholar needed)
  C. Manual DOI list     → comma-separated DOIs, direct OpenAlex lookup

Output: data/profiles/{author_id}.json
"""

import argparse
import json
import re
import time
from pathlib import Path

import pyalex
from pyalex import Works, Authors

pyalex.config.email = "zongrong@tamu.edu"

DATA_DIR = Path(__file__).parent.parent / "data" / "profiles"
DATA_DIR.mkdir(parents=True, exist_ok=True)


# ─── MODE A: Google Scholar ───────────────────────────────────────────────────

def fetch_from_scholar(profile_url: str, max_papers: int) -> dict:
    from scholarly import scholarly as sc

    match = re.search(r"user=([^&]+)", profile_url)
    if not match:
        raise ValueError("Cannot parse Google Scholar user ID from URL")
    author_id = match.group(1)

    print(f"  Fetching Google Scholar profile: {author_id}")
    author = sc.search_author_id(author_id)
    author = sc.fill(author, sections=["basics", "publications"])

    pubs = []
    for pub in author.get("publications", []):
        filled = sc.fill(pub)
        title = filled.get("bib", {}).get("title", "")
        doi   = filled.get("bib", {}).get("doi", "")
        cites = filled.get("num_citations", 0)
        if title:
            pubs.append({"title": title, "doi": doi, "citations": cites})
        time.sleep(0.5)

    pubs.sort(key=lambda x: x["citations"], reverse=True)

    return {
        "input_mode": "scholar",
        "author_id":  author_id,
        "author": {
            "name":        author.get("name", ""),
            "affiliation": author.get("affiliation", ""),
            "h_index":     author.get("hindex", 0),
            "interests":   author.get("interests", []),
        },
        "papers": pubs[:max_papers],
    }


# ─── MODE B: OpenAlex name search ─────────────────────────────────────────────

def fetch_from_name(name: str, max_papers: int) -> dict:
    print(f"  Searching OpenAlex for author: {name}")

    # Search author
    from pyalex import Authors as OAAuthors
    results = OAAuthors().search(name).get(per_page=5)
    if not results:
        raise ValueError(f"No author found in OpenAlex for name: {name}")

    # Take best match (most cited)
    author_data = sorted(results, key=lambda x: x.get("cited_by_count", 0), reverse=True)[0]
    author_oa_id = author_data["id"].split("/")[-1]
    stats = author_data.get("summary_stats", {})

    print(f"  Found: {author_data.get('display_name')} "
          f"({author_data.get('last_known_institutions', [{}])[0].get('display_name', '')})")

    # Fetch their top papers
    works = (
        Works()
        .filter(author={"id": author_data["id"]})
        .sort(cited_by_count="desc")
        .get(per_page=max_papers)
    )

    pubs = []
    for w in works:
        doi = w.get("doi", "")
        if doi:
            doi = doi.replace("https://doi.org/", "")
        pubs.append({
            "title":      w.get("title", ""),
            "doi":        doi,
            "citations":  w.get("cited_by_count", 0),
            "openalex_id": w.get("id", ""),
        })

    return {
        "input_mode": "openalex_name",
        "author_id":  author_oa_id,
        "author": {
            "name":        author_data.get("display_name", ""),
            "affiliation": (author_data.get("last_known_institutions") or [{}])[0]
                            .get("display_name", ""),
            "h_index":     stats.get("h_index", 0),
            "interests":   [t["display_name"] for t in
                            author_data.get("topics", [])[:5]],
        },
        "papers": pubs,
    }


# ─── MODE C: Manual DOI list ──────────────────────────────────────────────────

def fetch_from_dois(dois_str: str, author_name: str) -> dict:
    dois = [d.strip() for d in dois_str.split(",") if d.strip()]
    print(f"  Looking up {len(dois)} DOIs in OpenAlex...")

    pubs = []
    for doi in dois:
        doi_clean = doi.replace("https://doi.org/", "").strip()
        results = Works().filter(doi=doi_clean).get()
        if results:
            w = results[0]
            pubs.append({
                "title":       w.get("title", doi),
                "doi":         doi_clean,
                "citations":   w.get("cited_by_count", 0),
                "openalex_id": w.get("id", ""),
            })
            print(f"    OK {w.get('title','')[:60]}")
        else:
            print(f"    -- Not found: {doi}")
        time.sleep(0.2)

    safe_name = re.sub(r"[^\w]", "_", author_name.lower())

    return {
        "input_mode": "manual_dois",
        "author_id":  safe_name,
        "author": {
            "name":        author_name,
            "affiliation": "",
            "h_index":     0,
            "interests":   [],
        },
        "papers": sorted(pubs, key=lambda x: x["citations"], reverse=True),
    }


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Fetch applicant profile (multi-mode)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--scholar-url", help="Google Scholar profile URL")
    group.add_argument("--name",        help="Author name (OpenAlex search, no Scholar needed)")
    group.add_argument("--dois",        help="Comma-separated DOIs for manual paper list")

    parser.add_argument("--author-name", default="Applicant",
                        help="Required with --dois: applicant's full name")
    parser.add_argument("--max", type=int, default=8, help="Max papers to use")
    args = parser.parse_args()

    if args.scholar_url:
        result = fetch_from_scholar(args.scholar_url, args.max)
    elif args.name:
        result = fetch_from_name(args.name, args.max)
    else:
        result = fetch_from_dois(args.dois, args.author_name)

    out = DATA_DIR / f"{result['author_id']}.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nSaved → {out}")
    print(f"  Author:  {result['author']['name']}")
    print(f"  h-index: {result['author']['h_index']}")
    print(f"  Papers:  {len(result['papers'])}")
    print(f"\nNext step:")
    print(f"  python scripts/fetch_citations.py --profile {out}")


if __name__ == "__main__":
    main()
