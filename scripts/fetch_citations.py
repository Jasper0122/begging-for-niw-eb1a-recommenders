"""
Step 2: papers → citing authors via OpenAlex
Output: data/profiles/{author_id}_citations.json
"""

import argparse
import json
import time
from pathlib import Path

import pyalex
from pyalex import Works, Authors

pyalex.config.email = "zongrong@tamu.edu"

DATA_DIR = Path(__file__).parent.parent / "data" / "profiles"
MAX_CITING = 100


def find_openalex_id(paper: dict) -> str | None:
    if paper.get("doi"):
        doi = paper["doi"].replace("https://doi.org/", "").strip()
        results = Works().filter(doi=doi).get()
        if results:
            return results[0]["id"]

    results = Works().search(paper["title"]).get()
    if results:
        for r in results[:3]:
            if paper["title"].lower()[:30] in (r.get("title") or "").lower():
                return r["id"]
        return results[0]["id"]

    return None


def get_citing_authors(work_id: str) -> list[dict]:
    citing = (
        Works()
        .filter(cites=work_id)
        .select(["id", "title", "authorships", "publication_year"])
        .get(per_page=MAX_CITING)
    )

    authors = []
    for paper in citing:
        for authorship in paper.get("authorships", []):
            author = authorship.get("author", {})
            aid = author.get("id", "")
            if not aid:
                continue
            insts = authorship.get("institutions", [])
            inst  = insts[0].get("display_name", "") if insts else ""
            authors.append({
                "openalex_id":  aid,
                "name":         author.get("display_name", ""),
                "institution":  inst,
                "citing_paper": paper.get("title", ""),
                "citing_year":  paper.get("publication_year", 0),
            })
    return authors


def enrich(author: dict) -> dict:
    try:
        oa_id = author["openalex_id"].split("/")[-1]
        data  = Authors()[oa_id]
        stats = data.get("summary_stats", {})
        author["h_index"]    = stats.get("h_index", 0)
        author["works_count"] = data.get("works_count", 0)
    except Exception:
        author["h_index"]    = 0
        author["works_count"] = 0
    return author


def fetch(profile_path: str) -> dict:
    profile = json.loads(Path(profile_path).read_text(encoding="utf-8"))
    author_id = profile["author_id"]
    papers    = profile["papers"]

    all_candidates: dict[str, dict] = {}

    for i, paper in enumerate(papers):
        print(f"  [{i+1}/{len(papers)}] {paper['title'][:60]}...")
        oa_id = find_openalex_id(paper)
        if not oa_id:
            print("    -- Not found in OpenAlex")
            continue
        paper["openalex_id"] = oa_id
        print(f"    OK {oa_id.split('/')[-1]}")

        for a in get_citing_authors(oa_id):
            aid = a["openalex_id"]
            if aid in all_candidates:
                all_candidates[aid]["cite_count"] = \
                    all_candidates[aid].get("cite_count", 1) + 1
            else:
                a["cite_count"] = 1
                all_candidates[aid] = a

        time.sleep(0.3)

    candidates = list(all_candidates.values())

    # Pre-sort by cite_count + has institution before expensive enrich
    candidates.sort(key=lambda x: (x.get("cite_count", 1), bool(x.get("institution"))), reverse=True)

    # Only enrich top 50 — saves 80%+ of API calls
    enrich_limit = min(50, len(candidates))
    print(f"\nEnriching top {enrich_limit} of {len(candidates)} authors...")
    for i, c in enumerate(candidates[:enrich_limit]):
        if i % 10 == 0:
            print(f"  {i}/{enrich_limit}...")
        enrich(c)
        time.sleep(0.1)

    result = {
        "author_id":      author_id,
        "applicant_name": profile["author"]["name"],
        "citing_authors": candidates,
    }

    out = DATA_DIR / f"{author_id}_citations.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved → {out}  ({len(candidates)} authors)")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", required=True, help="Path to profile JSON")
    args = parser.parse_args()
    fetch(args.profile)
